import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, "..");
const repoRoot = path.resolve(frontendRoot, "..");
const figuresDir = path.join(repoRoot, "docs", "figures");
const metricsDir = path.join(repoRoot, "artifacts", "metrics");
const baseUrl = process.env.UI_BASE_URL || "http://localhost:5173";
const batchCsv = path.join(__dirname, "fixtures", "batch_smoke.csv");
// Fase 6 memakai nilai bawaan; Fase 7 dapat mengarahkan bukti ke berkas lain
// agar hasil regresi tidak menimpa artefak fase sebelumnya.
const figurePrefix = process.env.UI_FIGURE_PREFIX || "phase6";
const summaryPath = process.env.UI_SMOKE_SUMMARY
  ? path.resolve(repoRoot, process.env.UI_SMOKE_SUMMARY)
  : path.join(metricsDir, "phase6_ui_smoke.json");

function parseEnv(filePath) {
  const values = {};
  const content = fs.readFileSync(filePath, "utf8");
  for (const rawLine of content.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) continue;
    const match = line.match(/^([A-Za-z_][A-Za-z0-9_]*)=(.*)$/);
    if (!match) continue;
    let value = match[2].trim();
    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }
    values[match[1]] = value;
  }
  return values;
}

function findBrowser() {
  const candidates = [
    process.env.UI_BROWSER_PATH,
    "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
    "C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe",
    "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
  ].filter(Boolean);
  const found = candidates.find((candidate) => fs.existsSync(candidate));
  if (!found) {
    throw new Error("Edge/Chrome tidak ditemukan. Set UI_BROWSER_PATH.");
  }
  return found;
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const env = parseEnv(path.join(repoRoot, ".env"));
assert(env.ADMIN_USERNAME && env.ADMIN_PASSWORD, "ADMIN_USERNAME/ADMIN_PASSWORD tidak ada di .env");
assert(fs.existsSync(batchCsv), `Berkas uji tidak ditemukan: ${batchCsv}`);

fs.mkdirSync(figuresDir, { recursive: true });
fs.mkdirSync(metricsDir, { recursive: true });

const screenshots = [];
const steps = [];
const consoleErrors = [];
const failedResponses = [];
const expectedResponses = [];
let page;
let browser;
let completed = false;

process.on("unhandledRejection", (reason) => {
  const text = String(reason?.stack || reason);
  if (completed && text.includes("TargetClosedError")) {
    console.warn("Peringatan: penutupan peramban menyisakan navigasi tertunda (diabaikan setelah ringkasan).");
    return;
  }
  console.error(text);
  process.exitCode = 1;
});

process.on("uncaughtException", (error) => {
  const text = String(error?.stack || error);
  if (completed && text.includes("TargetClosedError")) {
    console.warn("Peringatan: penutupan peramban menyisakan navigasi tertunda (diabaikan setelah ringkasan).");
    return;
  }
  console.error(text);
  process.exitCode = 1;
});

async function step(name, action) {
  try {
    const detail = await action();
    steps.push({ name, status: "pass", detail: detail || "" });
    console.log(`PASS ${name}${detail ? `: ${detail}` : ""}`);
  } catch (error) {
    steps.push({ name, status: "fail", detail: error.message });
    console.error(`FAIL ${name}: ${error.message}`);
    throw error;
  }
}

async function shot(name) {
  const finalName = name.replace(/^phase6/, figurePrefix);
  const filePath = path.join(figuresDir, finalName);
  await page.screenshot({ path: filePath, fullPage: true, animations: "disabled" });
  screenshots.push(path.relative(repoRoot, filePath).replace(/\\/g, "/"));
  return filePath;
}

async function bodyText() {
  return page.locator("body").innerText();
}

async function main() {
  browser = await chromium.launch({ executablePath: findBrowser(), headless: true });
  const context = await browser.newContext({
    viewport: { width: 1440, height: 1000 },
    locale: "id-ID",
    acceptDownloads: true,
  });
  page = await context.newPage();

  page.on("console", (message) => {
    if (message.type() === "error") consoleErrors.push(message.text());
  });
  page.on("pageerror", (error) => consoleErrors.push(`pageerror: ${error.message}`));
  page.on("response", (response) => {
    if (response.status() >= 400) {
      failedResponses.push({ status: response.status(), url: response.url() });
    }
  });

  await step("Halaman prediksi publik tampil", async () => {
    await page.goto(`${baseUrl}/`, { waitUntil: "networkidle" });
    await page.getByRole("heading", { level: 1, name: "Pahami sentimen ulasan Access by KAI" }).waitFor();
    await page.getByText("API siap").waitFor({ timeout: 15000 });
    await shot("phase6-01-prediksi-publik.png");
    return "judul, form, dan status API terlihat";
  });

  await step("Prediksi tunggal berjalan", async () => {
    await page.getByLabel("Teks ulasan").fill(
      "Sering gagal saat bayar dan tiket tidak muncul, sangat mengecewakan.",
    );
    await page.getByRole("button", { name: "Analisis sentimen" }).click();
    await page.getByRole("heading", { name: /Sentimen/ }).waitFor({ timeout: 20000 });
    const text = await bodyText();
    assert(/Keyakinan model/.test(text), "Keyakinan model tidak muncul.");
    assert(/linear_svc-v1/.test(text), "Versi model tidak muncul.");
    assert(/Probabilitas per kelas/i.test(await page.locator("body").innerText()), "Probabilitas tidak muncul.");
    await shot("phase6-02-hasil-prediksi.png");
    return "hasil dan probabilitas tampil";
  });

  await step("Rute admin terlindungi", async () => {
    await page.goto(`${baseUrl}/dashboard`, { waitUntil: "networkidle" });
    await page.getByRole("heading", { name: "Masuk untuk mengelola analisis" }).waitFor();
    assert(new URL(page.url()).pathname === "/login", "Tidak diarahkan ke /login.");
    await shot("phase6-03-login.png");
    return "dialihkan ke halaman masuk";
  });

  await step("Login salah ditolak dengan pesan", async () => {
    await page.getByLabel("Nama pengguna", { exact: true }).fill(env.ADMIN_USERNAME);
    await page.getByLabel("Kata sandi", { exact: true }).fill("kata-sandi-salah-uji");
    await page.getByRole("button", { name: "Masuk", exact: true }).click();
    const alert = page.getByRole("alert");
    await alert.waitFor({ timeout: 15000 });
    const text = await alert.innerText();
    assert(/Nama pengguna atau kata sandi salah/i.test(text), `Pesan tidak sesuai: ${text}`);
    expectedResponses.push("/api/auth/login (401)");
    return "pesan galat tampil tanpa masuk";
  });

  await step("Login admin dan dashboard tampil", async () => {
    await page.getByLabel("Kata sandi", { exact: true }).fill(env.ADMIN_PASSWORD);
    const navigation = page.waitForURL("**/dashboard", { timeout: 20000 });
    await page.getByRole("button", { name: "Masuk", exact: true }).click();
    await navigation;
    await page.getByRole("heading", { name: "Ringkasan sentimen ulasan" }).waitFor();
    await page.locator(".recharts-surface").first().waitFor({ timeout: 20000 });
    await page.getByText("Rincian distribusi").waitFor();
    const text = await bodyText();
    assert(/6\.207/.test(text), "Total ulasan 6.207 tidak tampil.");
    await shot("phase6-04-dashboard.png");
    return "statistik, grafik, dan tabel distribusi tampil";
  });

  await step("Halaman ulasan, filter, dan detail", async () => {
    await page.getByRole("link", { name: "Ulasan", exact: true }).click();
    await page.waitForURL("**/reviews");
    await page.getByRole("heading", { name: "Jelajahi ulasan berlabel" }).waitFor();
    await page.getByLabel("Cari teks ulasan").fill("tiket");
    await page.getByLabel("Label", { exact: true }).selectOption("negatif");
    const response = page.waitForResponse(
      (item) => item.url().includes("/api/reviews?") && item.status() === 200,
    );
    await page.getByRole("button", { name: "Terapkan filter" }).click();
    await response;
    await page.getByText(/ulasan cocok/).waitFor();
    const countText = await page.getByText(/ulasan cocok/).innerText();
    const total = Number(countText.replace(/\./g, "").match(/\d+/)?.[0] || 0);
    assert(total > 0, "Filter tidak menghasilkan data.");
    await page.getByRole("button", { name: "Detail" }).first().click();
    await page.getByRole("heading", { name: "Detail ulasan" }).waitFor();
    await shot("phase6-05-ulasan-filter.png");
    return `${total} ulasan cocok, detail terbuka`;
  });

  await step("Prediksi massal CSV dan unduh hasil", async () => {
    await page.getByRole("link", { name: "Prediksi massal", exact: true }).click();
    await page.waitForURL("**/batch");
    await page.getByRole("heading", { name: "Analisis banyak ulasan sekaligus" }).waitFor();
    await page.locator('input[type="file"]').setInputFiles(batchCsv);
    await page.getByRole("button", { name: "Mulai prediksi" }).click();
    await page.getByRole("heading", { name: "Prediksi selesai" }).waitFor({ timeout: 30000 });
    const text = await bodyText();
    assert(/3 berhasil, 1 gagal/.test(text), "Ringkasan hasil tidak sesuai (harus 3 berhasil, 1 gagal).");
    const downloadPromise = page.waitForEvent("download", { timeout: 15000 });
    await page.getByRole("button", { name: "Unduh hasil CSV" }).click();
    const download = await downloadPromise;
    const savedDownload = path.join(metricsDir, "phase6_batch_result.csv");
    await download.saveAs(savedDownload);
    assert(fs.existsSync(savedDownload), "Unduhan hasil tidak terbentuk.");
    assert(/^prediksi_massal_.*\.csv$/.test(download.suggestedFilename()), "Nama berkas hasil tidak sesuai.");
    await download.delete();
    await shot("phase6-06-prediksi-massal.png");
    return "3 berhasil, 1 gagal, CSV terunduh";
  });

  await step("Riwayat prediksi dan hapus satu catatan", async () => {
    await page.getByRole("link", { name: "Riwayat", exact: true }).click();
    await page.waitForURL("**/predictions");
    await page.getByRole("heading", { name: "Prediksi yang pernah dijalankan" }).waitFor();
    await page.locator("tbody tr").first().waitFor({ timeout: 15000 });
    const rowsBefore = await page.locator("tbody tr").count();
    assert(rowsBefore > 0, "Riwayat kosong.");
    const deletedId = await page.locator("tbody tr").first().getAttribute("data-prediction-id");
    assert(deletedId, "ID prediksi tidak ditemukan pada baris pertama.");
    await shot("phase6-07-riwayat.png");

    page.once("dialog", (dialog) => dialog.accept());
    const deleted = page.waitForResponse(
      (item) =>
        item.url().includes("/api/predictions/") &&
        item.request().method() === "DELETE" &&
        item.status() === 200,
    );
    const refreshed = page.waitForResponse(
      (item) => item.url().includes("/api/predictions?") && item.status() === 200,
    );
    await page.getByRole("button", { name: "Hapus", exact: true }).first().click();
    await deleted;
    await refreshed;
    await page.waitForFunction(
      (predictionId) => !document.querySelector(`tr[data-prediction-id="${predictionId}"]`),
      deletedId,
      { timeout: 15000 },
    );
    return `${rowsBefore} catatan di halaman, id ${deletedId} dihapus`;
  });

  await step("Halaman model dan metrik", async () => {
    await page.getByRole("link", { name: "Model", exact: true }).click();
    await page.waitForURL("**/model");
    await page.getByRole("heading", { name: "Informasi dan metrik model aktif" }).waitFor();
    await page.locator(".recharts-surface").first().waitFor({ timeout: 20000 });
    const text = await bodyText();
    assert(/F1 makro uji/.test(text), "Metrik F1 makro uji tidak tampil.");
    assert(/0,5635/.test(text), "F1 makro uji 0,5635 tidak tampil.");
    assert(/Matriks konfusi/.test(text), "Matriks konfusi tidak tampil.");
    await shot("phase6-08-model.png");
    return "metrik, perbandingan, dan matriks konfusi tampil";
  });

  await step("Keluar dan sesi dibersihkan", async () => {
    await page.getByRole("button", { name: "Keluar" }).click();
    await page.waitForURL("**/login", { timeout: 15000 });
    const storage = await page.evaluate(() => ({
      token: localStorage.getItem("kai_token"),
      user: localStorage.getItem("kai_user"),
    }));
    assert(!storage.token && !storage.user, "Token masih tersimpan setelah keluar.");
    await page.goto(`${baseUrl}/model`, { waitUntil: "networkidle" });
    assert(new URL(page.url()).pathname === "/login", "Rute admin masih terbuka setelah keluar.");
    return "token terhapus, rute admin kembali terkunci";
  });

  await step("Tampilan seluler dan menu", async () => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${baseUrl}/`, { waitUntil: "networkidle" });
    const menu = page.getByRole("button", { name: "Menu" });
    await menu.waitFor();
    assert(await menu.isVisible(), "Tombol menu tidak terlihat.");
    await menu.click();
    await page.getByRole("link", { name: "Masuk admin" }).waitFor();
    await shot("phase6-09-mobile-menu.png");
    await page.waitForTimeout(300);
    return "tata letak 390 px dan menu seluler berfungsi";
  });

  const unexpectedResponses = failedResponses.filter(
    (item) => !(item.status === 401 && item.url.includes("/api/auth/login")),
  );
  const unexpectedConsoleErrors = consoleErrors.filter(
    (message) => !/401|Unauthorized|Failed to load resource/i.test(message),
  );
  assert(unexpectedResponses.length === 0, `Respons gagal tak terduga: ${JSON.stringify(unexpectedResponses)}`);
  assert(
    unexpectedConsoleErrors.length === 0,
    `Galat konsol tak terduga: ${JSON.stringify(unexpectedConsoleErrors)}`,
  );

  const summary = {
    status: "passed",
    executed_at: new Date().toISOString(),
    base_url: baseUrl,
    browser: findBrowser(),
    viewport: "1440x1000 (desktop), 390x844 (mobile)",
    steps,
    screenshots,
    expected_responses: expectedResponses,
    console_errors: consoleErrors,
    failed_responses: failedResponses,
    unexpected_console_errors: unexpectedConsoleErrors,
    unexpected_responses: unexpectedResponses,
  };
  fs.mkdirSync(path.dirname(summaryPath), { recursive: true });
  fs.writeFileSync(
    summaryPath,
    `${JSON.stringify(summary, null, 2)}\n`,
    "utf8",
  );
  completed = true;
  console.log(JSON.stringify({ status: summary.status, steps: steps.length, screenshots: screenshots.length }));
}

try {
  await main();
} catch (error) {
  if (page) {
    try {
      await page.screenshot({
        path: path.join(figuresDir, `${figurePrefix}-99-kegagalan.png`),
        fullPage: true,
      });
    } catch {
      // abaikan kegagalan tangkapan layar saat sudah gagal
    }
  }
  const summary = {
    status: "failed",
    executed_at: new Date().toISOString(),
    base_url: baseUrl,
    error: error.message,
    steps,
    screenshots,
    console_errors: consoleErrors,
    failed_responses: failedResponses,
  };
  fs.writeFileSync(
    summaryPath,
    `${JSON.stringify(summary, null, 2)}\n`,
    "utf8",
  );
  console.error(JSON.stringify({ status: "failed", error: error.message }));
  process.exitCode = 1;
} finally {
  if (browser) {
    try {
      await browser.close();
    } catch (error) {
      if (!completed) throw error;
      console.warn("Peringatan: peramban ditutup dengan navigasi tertunda.");
    }
  }
}
