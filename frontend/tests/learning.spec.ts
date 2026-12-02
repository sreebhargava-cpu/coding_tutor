import { test, expect, Page } from "@playwright/test";

test("signup explains invalid usernames and accepts a valid account", async ({ page }) => {
  let registrationRequests = 0;
  page.on("request", (request) => {
    if (request.url().endsWith("/api/auth/register")) registrationRequests++;
  });
  await page.goto("/");
  await page.getByRole("button", { name: "New here? Create an account" }).click();
  const username = page.getByLabel("Username", { exact: true });
  const submit = page.getByRole("button", { name: "Create account", exact: true });
  await username.fill("Siddharth S");
  await page.getByLabel("Display name", { exact: true }).fill("Siddy");
  await page.getByLabel("Password", { exact: true }).fill("strong-password-123");
  await submit.click();
  await expect(page.getByRole("alert")).toContainText("No spaces");
  expect(registrationRequests).toBe(0);

  // Older browsers may skip native validation: the actual API error must still be useful.
  await page.locator("form").evaluate((form: HTMLFormElement) => { form.noValidate = true; });
  const rejected = page.waitForResponse((response) =>
    response.url().endsWith("/api/auth/register") && response.status() === 422);
  await submit.click();
  await rejected;
  await expect(page.getByRole("alert")).toContainText("Username can contain only");
  await expect(page.getByRole("alert")).not.toContainText("Please check the submitted fields");

  await page.locator("form").evaluate((form: HTMLFormElement) => { form.noValidate = false; });
  await username.fill(`siddharth_s_${Date.now()}`);
  await submit.click();
  await expect(page.getByRole("button", { name: "Learning studio", exact: true })).toBeVisible();
});

async function register(page: Page, role = "learner") {
  await page.goto("/");
  await page
    .getByRole("button", { name: "New here? Create an account" })
    .click();
  await page
    .getByLabel("Username", { exact: true })
    .fill(`${role}_${Date.now()}_${Math.floor(Math.random() * 100000)}`);
  await page
    .getByLabel("Display name")
    .fill(role === "teacher" ? "Test Teacher" : "Test Learner");
  await page
    .getByLabel("Password", { exact: true })
    .fill("strong-password-123");
  await page.getByLabel("Account type").selectOption(role);
  await page
    .getByRole("button", { name: "Create account", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Learning studio", exact: true }),
  ).toBeVisible();
}
async function editor(page: Page, code: string) {
  await page.locator(".monaco-editor").first().click();
  await page.keyboard.press("ControlOrMeta+a");
  await page.keyboard.insertText(code);
}

test("learner workflow: save, hints, run, trace, history, notebook, prediction and mastery", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await register(page);
  await page.getByRole("button", { name: "Workspace", exact: true }).click();
  await expect(page.locator(".monaco-editor").first()).toBeVisible();
  await editor(page, "def celsius_to_fahrenheit(celsius):\n    return 0");
  await page
    .getByRole("button", { name: "Get Socratic Hint", exact: true })
    .click();
  await expect(page.getByText("Curated Nudge", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Run Code", exact: false }).click();
  await expect(
    page.getByRole("button", { name: "Run Code", exact: false }),
  ).toBeEnabled();
  await page
    .getByRole("button", { name: "Learning studio", exact: true })
    .click();
  await page
    .getByRole("button", { name: "Mistake notebook", exact: true })
    .click();
  await expect(page.getByText("Review due", { exact: true })).toBeVisible();
  await page
    .getByRole("button", { name: "Review original", exact: true })
    .click();
  await editor(
    page,
    "def celsius_to_fahrenheit(celsius):\n    return celsius * 9 / 5 + 32",
  );
  await page.getByRole("button", { name: "Run Code", exact: false }).click();
  await expect(
    page.getByRole("button", { name: "Run Code", exact: false }),
  ).toBeEnabled();
  await page.getByRole("button", { name: "Visualize execution" }).click();
  await expect(
    page.getByRole("button", { name: "Next step", exact: true }),
  ).toBeEnabled();
  await page.getByRole("button", { name: "Next step", exact: true }).click();
  await expect(page.getByRole("dialog")).toContainText("Call stack");
  await page.getByRole("button", { name: "Close visualizer" }).click();
  await expect(
    page.getByRole("button", { name: "Check prediction", exact: true }),
  ).toHaveCount(0);
  await expect(page.getByText("Predict the output")).toHaveCount(0);
  await page.getByRole("button", { name: "Code Quality", exact: true }).click();
  await expect(
    page.getByText("Readability & Quality Score", { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page
    .getByRole("button", { name: "Explain Concept", exact: true })
    .click();
  await page
    .getByPlaceholder(/Ask anything/i)
    .fill("Explain recursion from scratch");
  await page.getByRole("button", { name: "Explain", exact: true }).click();
  await expect(page.getByText(/^Recursion is a technique where/)).toContainText(/base case/i);
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page
    .getByRole("button", { name: "Learning studio", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Concept mastery" }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Attempt history", exact: true })
    .click();
  await page
    .getByLabel("Problem", { exact: true })
    .selectOption("p1_celsius_to_fahrenheit");
  const choices = await page
    .getByLabel("Earlier attempt")
    .locator("option")
    .allTextContents();
  expect(choices.length).toBe(3);
  await page.getByLabel("Earlier attempt").selectOption({ index: 2 });
  await page.getByLabel("Later attempt").selectOption({ index: 1 });
  await expect(page.getByLabel("Attempt code comparison")).toBeVisible();
  await page
    .getByLabel("Explain the fix")
    .fill("I restored the conversion formula.");
  await page.getByRole("button", { name: "Save reflection" }).click();
  await expect(
    page.getByText("Saved successfully.", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText("Loading your learning data�")).toHaveCount(0);
  await page.screenshot({
    path: "test-results/attempt-history.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Workspace", exact: true }).click();
  await page.reload();
  await page.getByRole("button", { name: "Workspace", exact: true }).click();
  await expect(page.locator(".monaco-editor").first()).toContainText(
    "celsius * 9 / 5 + 32",
  );
  expect(errors).toEqual([]);
});

test("real worker: interrupt infinite loops, enforce timeout, recover, capture trace and bound output", async ({
  page,
}) => {
  await page.goto("/");
  const result = await page.evaluate(async () => {
    const service = await import("/src/services/pyodideService.ts");
    await service.getPyodide();
    const infinite = service.runWithInput("while True:\n    pass", "");
    await new Promise((r) => setTimeout(r, 300));
    service.stopExecution();
    const cancelled = await infinite;
    const recovered = await service.runWithInput("print('recovered')", "");
    const timeout = await service.runWithInput("while True:\n    pass", "");
    const output = await service.runWithInput("print('x' * 100000)", "");
    const trace = await service.traceCode(
      "def sum_to(n):\n    total = 0\n    for i in range(n):\n        total += i\n    return total",
      "sum_to",
      [{ input: [4], expected: 6 }],
    );
    const exceptions = await service.executeAndTestCode(
      'def fail(n):\n    raise ValueError("bad")',
      "fail",
      [{ input: [1], expected: "EXCEPTION:ValueError" }],
    );
    const syntax = await service.runWithInput("def broken(:", "");
    const io = await service.runWithInput(
      'name = input("Name: ")\nprint(name)',
      "Ada",
    );
    return {
      cancelled,
      recovered,
      timeout,
      output,
      trace,
      exceptions,
      syntax,
      io,
    };
  });
  expect(result.cancelled.error_type).toBe("Cancelled");
  expect(result.recovered.stdout).toBe("recovered\n");
  expect(result.timeout.status).toBe("timeout");
  expect(result.output.stdout.length).toBeLessThanOrEqual(50000);
  expect(result.output.stdout).toContain("[Output truncated]");
  expect(
    result.trace.steps.some((s: any) => s.locals.total === "6"),
  ).toBeTruthy();
  expect(
    result.trace.steps.some((s: any) => s.stack.includes("sum_to")),
  ).toBeTruthy();
  expect(result.exceptions.status).toBe("passed");
  expect(result.syntax.status).toBe("syntax_error");
  expect(result.io.stdout).toContain("Ada");
});

test("teacher creates classroom and assignment; learner joins and sees work", async ({
  browser,
}) => {
  const teacher = await browser.newPage();
  const learner = await browser.newPage();
  await register(teacher, "teacher");
  await teacher
    .getByRole("button", { name: "Learning studio", exact: true })
    .click();
  await teacher.getByRole("button", { name: "Classroom", exact: true }).click();
  await teacher.getByLabel("New classroom name").fill("Python learners");
  await teacher
    .getByRole("button", { name: "Create classroom", exact: true })
    .click();
  const code = await teacher.locator("code").textContent();
  await teacher.getByLabel("Assignment title").fill("Practice conversions");
  await teacher
    .getByRole("button", { name: "Assign problem", exact: true })
    .click();
  await expect(
    teacher.getByText("Practice conversions", { exact: true }),
  ).toBeVisible();
  await register(learner);
  await learner
    .getByRole("button", { name: "Learning studio", exact: true })
    .click();
  await learner.getByRole("button", { name: "Classroom", exact: true }).click();
  await learner.getByLabel("Join a classroom with a code").fill(code!);
  await learner
    .getByRole("button", { name: "Join classroom", exact: true })
    .click();
  await expect(
    learner.getByText("Practice conversions", { exact: false }),
  ).toBeVisible();
  await learner
    .getByRole("button", { name: "Open problem", exact: true })
    .click();
  await expect(learner.locator(".monaco-editor").first()).toBeVisible();
  await teacher
    .getByRole("button", { name: "Refresh learning data", exact: true })
    .click();
  await expect(
    teacher.getByRole("cell", { name: "Test Learner", exact: true }),
  ).toBeVisible();
  await teacher.screenshot({
    path: "test-results/classroom.png",
    fullPage: true,
  });
  await teacher.close();
  await learner.close();
});

// Catalog coverage uses the actual browser interpreter, not a mocked executor.
test("catalog filters paginate 200 problems and open a tree exercise", async ({
  page,
}) => {
  await register(page);
  await expect(
    page.getByText(
      "200 curated curriculum challenges and your custom generated problems",
      { exact: true },
    ),
  ).toBeVisible();
  await expect(page.getByTestId("problem-card")).toHaveCount(24);
  await page
    .getByRole("button", { name: "Next problem page", exact: true })
    .click();
  await expect(
    page.getByRole("status", { name: "Problem count" }),
  ).toContainText("Page 2 of 9");
  await page.getByLabel("Filter by topic").selectOption("Trees & BSTs");
  await expect(page.getByTestId("problem-card")).toHaveCount(20);
  await expect(
    page.getByRole("status", { name: "Problem count" }),
  ).toContainText("Page 1 of 1");
  await page
    .getByLabel("Search problems", { exact: true })
    .fill("Nearest Leaf Depth");
  await expect(page.getByTestId("problem-card")).toHaveCount(1);
  await page.getByTestId("problem-card").click();
  await expect(
    page.getByRole("heading", { name: "Nearest Leaf Depth", exact: true }),
  ).toBeVisible();
  await expect(page.locator(".monaco-editor").first()).toContainText(
    "tree_from_level_order",
  );
  await page.getByRole("button", { name: "Home", exact: true }).click();
  await page.getByLabel("Filter by progress").selectOption("Solved");
  await expect(page.getByTestId("problem-card")).toHaveCount(0);
  await expect(
    page.getByText("No problems match your current search and filters."),
  ).toBeVisible();
});

test("all 850 new curriculum cases execute correctly inside Pyodide", async ({
  page,
}) => {
  const { readFileSync } = await import("node:fs");
  const source = readFileSync(
    new URL("../../scripts/curriculum_catalog.py", import.meta.url),
    "utf8",
  );
  const catalog = JSON.parse(
    readFileSync(
      new URL("../../backend/app/interview_curriculum.json", import.meta.url),
      "utf8",
    ),
  );
  const tests = catalog.flatMap((p: any) =>
    p.test_cases.map((c: any) => ({
      input: [p.id, c.input],
      expected: c.expected,
    })),
  );
  const code =
    source +
    '\n\ndef validate_reference(problem_id, args):\n    entry = next(p for p in CATALOG if p["id"] == problem_id)\n    return entry["oracle"](*args)\n';
  await page.goto("/");
  const result = await page.evaluate(
    async ({ code, tests }) => {
      const service = await import("/src/services/pyodideService.ts");
      return service.executeAndTestCode(code, "validate_reference", tests);
    },
    { code, tests },
  );
  expect(result.error_message || "").toBe("");
  expect(result.status).toBe("passed");
  expect(result.passed_tests).toBe(850);
});
