import { test, expect, Page } from "@playwright/test";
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
    page.getByRole("button", { name: "Run this exercise", exact: true }),
  ).toHaveCount(0);
  await page.getByLabel("Your prediction").fill("6");
  await page.getByRole("button", { name: "Check prediction" }).click();
  await expect(
    page.getByRole("button", { name: "Run this exercise", exact: true }),
  ).toBeVisible();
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
