const { test, expect } = require("#e2e/fixtures");

test("syncs corner and empty-view period filters to API as_of date", async ({ page }) => {
  const requestedDates = [];
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (url.pathname === "/api/facilities") {
      requestedDates.push(url.searchParams.get("current_date"));
    }
  });

  await page.goto("/", { waitUntil: "domcontentloaded" });

  const cornerDateInput = page.locator('facility-map .map-container input[type="date"]');
  const emptyViewDateInput = page.locator('facility-map .map-empty-view input[type="date"]');

  await expect(cornerDateInput).toHaveValue("2020-12-31");
  await expect(emptyViewDateInput).toHaveValue("2020-12-31");

  await cornerDateInput.fill("2021-01-15");
  await cornerDateInput.dispatchEvent("change");

  await expect
    .poll(() => requestedDates.includes("2021-01-15"))
    .toBe(true);

  await expect(cornerDateInput).toHaveValue("2020-12-31");
  await expect(emptyViewDateInput).toHaveValue("2020-12-31");
});

test("ignores a slower response for a previously selected date", async ({ page }) => {
  await page.goto("/", { waitUntil: "domcontentloaded" });
  const input = page.locator('facility-map .map-container input[type="date"]');
  await expect(input).toHaveValue("2020-12-31");

  await page.locator("facility-map").evaluate(async (map) => {
    const originalFetch = window.fetch;
    let release;
    const delayed = new Promise((resolve) => { release = resolve; });
    window.fetch = async (url) => {
      const date = new URL(url, location.href).searchParams.get("current_date");
      if (date === "2020-01-01") await delayed;
      return Response.json({ ...map.geojson, as_of: date });
    };
    try {
      const first = map.loadFacilities("2020-01-01");
      await map.loadFacilities("2020-02-01");
      release();
      await first;
    } finally {
      window.fetch = originalFetch;
    }
  });

  await expect(input).toHaveValue("2020-02-01");
});

test("keeps a newly selected date while its request is debounced", async ({ page }) => {
  await page.goto("/", { waitUntil: "domcontentloaded" });
  const input = page.locator('facility-map .map-container input[type="date"]');
  await expect(input).toHaveValue("2020-12-31");

  const displayed = await page.locator("facility-map").evaluate(async (map) => {
    const previous = map.loadFacilities("2020-12-31");
    const field = map.periodFilterControl.filter.input;
    field.value = "2020-06-15";
    field.dispatchEvent(new Event("change"));
    await previous;
    return field.value;
  });

  expect(displayed).toBe("2020-06-15");
  await expect(input).toHaveValue("2020-12-31");
});
