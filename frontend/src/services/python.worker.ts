// Python is confined to this disposable worker, never the UI thread.
const scope = self as any;
let runtime: Promise<any> | undefined;
async function python() {
  if (!runtime)
    runtime = (async () => {
      const base = `${scope.location.origin}/python/`;
      const { loadPyodide } = await import(
        /* @vite-ignore */ `${base}pyodide.mjs`
      );
      return loadPyodide({ indexURL: base });
    })();
  return runtime;
}
scope.onmessage = async ({ data }: MessageEvent) => {
  const { id, mode, code, functionName, tests = [], input = "" } = data;
  try {
    const py = await python();
    if (mode === "ready") {
      scope.postMessage({ id, result: true });
      return;
    }
    py.globals.set(
      "_request_json",
      JSON.stringify({ mode, code, functionName, tests, input }),
    );
    const raw = await py.runPythonAsync(`
import json, sys, io, traceback, math
_request = json.loads(_request_json)
class _LimitedOutput(io.StringIO):
    def write(self, value):
        remaining = max(0, 50000 - self.tell())
        if remaining:
            super().write(value[:remaining])
        return len(value)
_out, _err = _LimitedOutput(), _LimitedOutput()
_old_out, _old_err = sys.stdout, sys.stderr
_lines = iter(_request['input'].split('\\n') if _request['input'] else [])
def _input(prompt=''):
    print(prompt, end='')
    try:
        return next(_lines)
    except StopIteration:
        raise EOFError('No more input lines; add input before running.')
_student = {'__name__': '__main__', 'input': _input}
_result = {'status': 'success', 'stdout': '', 'stderr': '', 'passed_tests': 0, 'total_tests': len(_request['tests']), 'test_results': [], 'steps': [], 'truncated': False}
def _safe(value):
    if type(value) in (str, int, float, bool, type(None), list, tuple, dict, set):
        return repr(value)[:300]
    return '<' + type(value).__name__ + '>'
def _trace(frame, event, arg):
    if frame.f_code.co_filename != '<student_code>' or event not in ('line', 'return'):
        return _trace
    if len(_result['steps']) >= 500:
        _result['truncated'] = True
        sys.settrace(None)
        return None
    stack, cursor = [], frame
    while cursor:
        if cursor.f_code.co_filename == '<student_code>':
            stack.append(cursor.f_code.co_name)
        cursor = cursor.f_back
    _result['steps'].append({'line': frame.f_lineno, 'event': event, 'function': frame.f_code.co_name,
        'locals': {k: _safe(v) for k,v in list(frame.f_locals.items())[:40] if not k.startswith('__')},
        'stack': list(reversed(stack)), 'return_value': _safe(arg) if event == 'return' else None})
    return _trace
def _error(exc):
    frames = [f for f in traceback.extract_tb(exc.__traceback__) if f.filename == '<student_code>']
    tb_text = ''.join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    return {'error_type': type(exc).__name__, 'error_message': str(exc)[:2000],
            'error_line': exc.lineno if isinstance(exc, SyntaxError) else frames[-1].lineno if frames else None,
            'traceback': tb_text[-1500:]}
try:
    sys.stdout, sys.stderr = _out, _err
    if _request['mode'] == 'trace':
        sys.settrace(_trace)
    exec(compile(_request['code'], '<student_code>', 'exec'), _student)
    if _request['mode'] in ('test', 'trace'):
        _fn = _student.get(_request['functionName'])
        _tests = _request['tests'][:1] if _request['mode'] == 'trace' else _request['tests']
        for index, test in enumerate(_tests):
            expected = test['expected']
            detail = {'test_index': index, 'input_str': repr(test['input']), 'expected_str': repr(expected), 'actual_str': '', 'passed': False, 'is_hidden': bool(test.get('is_hidden'))}
            try:
                if not callable(_fn):
                    raise NameError('Define the required function: ' + _request['functionName'])
                actual = _fn(*test['input'])
                detail['actual_str'] = _safe(actual)
                expects_error = isinstance(expected, str) and expected.startswith('EXCEPTION:')
                detail['passed'] = False if expects_error else (math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-4) if isinstance(expected, float) and type(actual) in (float, int) else actual == expected)
            except BaseException as exc:
                if expected == 'EXCEPTION:' + type(exc).__name__:
                    detail['passed'] = True
                    detail['actual_str'] = type(exc).__name__
                else:
                    detail['error'] = str(exc)[:2000]
                    if 'error_type' not in _result:
                        _result.update(_error(exc))
            _result['test_results'].append(detail)
        _result['passed_tests'] = sum(bool(t['passed']) for t in _result['test_results'])
        _result['total_tests'] = len(_tests)
        _result['status'] = 'runtime_error' if 'error_type' in _result else 'passed' if _tests and _result['passed_tests'] == len(_tests) else 'wrong_answer'
except BaseException as exc:
    _result.update(_error(exc))
    _result['status'] = 'syntax_error' if isinstance(exc, SyntaxError) else 'runtime_error'
finally:
    sys.settrace(None)
    sys.stdout, sys.stderr = _old_out, _old_err
def _captured(stream):
    value = stream.getvalue()
    return value[:49970] + '\\n[Output truncated]' if len(value) >= 50000 else value
_result['stdout'], _result['stderr'] = _captured(_out), _captured(_err)
json.dumps(_result)
`);
    scope.postMessage({ id, result: JSON.parse(raw) });
  } catch (error) {
    scope.postMessage({ id, error: String(error) });
  }
};
export {};
