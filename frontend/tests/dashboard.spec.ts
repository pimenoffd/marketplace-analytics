import { expect, test } from "@playwright/test";

test("От прибыли до партии, приход, продажа, обновление и сброс", async ({
  page,
}) => {
  await page.goto("/");
  const profit = page.locator(".metric.featured");
  const modal = page.getByRole("dialog");
  const nav = page.locator("nav");
  await expect(profit).toContainText("1 610 ₽");
  await profit.click();
  await modal.getByText("05.12.2026", { exact: true }).first().click();
  await expect(modal).toContainText("800 ₽");
  await expect(modal).toContainText("1 000 ₽");
  await page.keyboard.press("Escape");
  await nav.getByText("Закупки").click();
  await page.getByText("Добавить закупку").click();
  await modal.getByLabel("Цена закупки").fill("700");
  await modal.getByText("Сохранить").click();
  await expect(modal).toBeHidden();
  await nav.getByText("Обзор").click();
  await expect(page.locator(".metrics")).toContainText("3 500 ₽");
  await page.getByText("Добавить продажу").click();
  await modal.getByLabel("Цена продажи").fill("1500");
  await modal.getByText("Рассчитать").click();
  await expect(modal.locator(".preview")).toContainText("500 ₽");
  await modal.getByLabel("Комиссия").fill("50");
  await expect(modal.locator(".preview")).toBeHidden();
  await modal.getByText("Сохранить").click();
  await expect(profit).toContainText("2 060 ₽");
  await page.getByText("Сбросить данные").click();
  await modal.getByText("Сбросить", { exact: true }).click();
  await expect(profit).toContainText("1 610 ₽");
});

test("Фильтры и демо на мобильном", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.locator(".metric.featured")).toContainText("1 610 ₽");
  await page.getByLabel("Площадка").selectOption("WB");
  await expect(page.locator(".metric.featured")).toContainText("200 ₽");
  await expect(page.locator(".metrics")).toContainText("2 800 ₽");
  await page.getByLabel("Набор данных").selectOption("2");
  await expect(page.locator(".metric.featured")).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
});

test("Локальная сводка и источники ответа", async ({ page }) => {
  await page.goto("/");
  await page.locator("nav").getByText("ИИ-аналитик").click();
  await page.getByText("Сравни площадки").click();
  await expect(page.locator(".answer")).toContainText("1 410 ₽");
  await page.locator(".source-link").first().click();
  await expect(page.getByRole("dialog")).toContainText("800 ₽");
});

test("Сравнение с предыдущим периодом", async ({ page }) => {
  await page.goto("/");
  await page.locator('.filters input[type="date"]').first().fill("2026-12-06");
  await expect(page.locator(".metric.featured")).toContainText("960 ₽");
  await expect(page.locator(".metric.featured")).toContainText("+310 ₽");
});

test("Юнит-экономика по товарам, фильтрам и убыткам", async ({ page }) => {
  await page.route("**/api/assistant/brief?*", (route) =>
    route.fulfill({ json: { answer: "" } }),
  );
  await page.goto("/");
  await page.locator("nav").getByText("Аналитика").click();
  const items = page.locator(".unit-product");
  await expect(items).toHaveCount(2);
  await expect(items.filter({ hasText: "Товар А" })).toContainText("283,33 ₽");
  await expect(items.filter({ hasText: "Товар Б" })).toContainText("380 ₽");
  await page.getByLabel("Площадка").selectOption("WB");
  await expect(items).toHaveCount(1);
  await expect(items).toContainText("200 ₽");
  await page.locator('.filters input[type="date"]').last().fill("2026-12-04");
  await expect(page.locator(".unit-economics")).toContainText("Нет продаж");
  await page.getByLabel("Набор данных").selectOption("2");
  await expect(items).toHaveCount(6);
  await expect(page.locator(".unit-note").first()).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
});
