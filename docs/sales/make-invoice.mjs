#!/usr/bin/env node
/**
 * ReadMySite invoice / receipt maker: builds a one-page A4 PDF.
 *
 * 1. Invoice (before payment):
 *    node docs/sales/make-invoice.mjs --client "Dr. Rao" --business "BrightSmile Dental" \
 *      --website brightsmile.example --email rao@brightsmile.example --option dfy --founding
 *
 * 2. Receipt (after payment): same details, plus the SAME invoice number, the payment date
 *    and the UPI reference (UTR) from your payment app:
 *    node docs/sales/make-invoice.mjs --number RMS-2026-001 --paid 2026-12-20 --utr 4123456789 ...
 *
 * Options:
 *   --option diy|dfy   Fix Pack: Do-it-yourself or Done for you (required)
 *   --founding         founding customer price (first 10 customers)
 *   --number X         reuse an invoice number (for the receipt); otherwise the next free number
 *   --date YYYY-MM-DD  invoice date (default: today)
 *   --html             also keep the page as .html (to look at it in a browser)
 *
 * Your UPI ID, payee name and city come from the .env file in the project folder
 * (INVOICE_UPI_ID, INVOICE_PAYEE_NAME, INVOICE_CITY), so they never go into the code or GitHub.
 * (The same names set in the terminal for one run override .env.)
 * PDFs are saved in invoices/ (ignored by git: they hold clients' details).
 * Needs Microsoft Edge (already on Windows) to turn the page into a PDF.
 */

import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const OUT_DIR = path.join(ROOT, "invoices");
const LOGO = path.join(ROOT, "frontend", "public", "email", "logo.png");
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";

// Prices approved on 2026-12-16 (docs/sales/fix-pack.html). Change both places together.
const OPTIONS = {
  diy: { name: "AI Visibility Fix Pack: Do-it-yourself", regular: 1999, founding: 999, days: 3,
         detail: "Report, robots.txt rules, FAQ + FAQ schema, business schema, llms.txt, answer-first intro and page titles, as ready-to-paste files with step-by-step instructions. Free re-check report after 2 weeks." },
  dfy: { name: "AI Visibility Fix Pack: Done for you", regular: 3499, founding: 1749, days: 5,
         detail: "Report, robots.txt rules, FAQ + FAQ schema, business schema, llms.txt, answer-first intro and page titles, installed on your website. Free re-check report after 2 weeks." },
};

// ---------- inputs ----------

function args() {
  const out = {};
  const list = process.argv.slice(2);
  for (let i = 0; i < list.length; i++) {
    if (!list[i].startsWith("--")) continue;
    const key = list[i].slice(2);
    const next = list[i + 1];
    out[key] = next && !next.startsWith("--") ? (i++, next) : true;
  }
  return out;
}

function readEnv() {
  const file = path.join(ROOT, ".env");
  const env = {};
  if (!fs.existsSync(file)) return env;
  for (const line of fs.readFileSync(file, "utf8").split(/\r?\n/)) {
    const m = line.match(/^\s*(INVOICE_[A-Z_]+)\s*=\s*(.*?)\s*$/); // only our own keys are read
    if (m) env[m[1]] = m[2].replace(/^(["'])(.*)\1$/, "$2");
  }
  for (const [key, value] of Object.entries(process.env)) {
    if (key.startsWith("INVOICE_") && value) env[key] = value; // a one-off setting wins
  }
  return env;
}

function fail(message) {
  console.error(`\n${message}\n`);
  process.exit(1);
}

function nextNumber(year) {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  const used = fs.readdirSync(OUT_DIR)
    .map((f) => f.match(new RegExp(`^RMS-${year}-(\\d{3})`)))
    .filter(Boolean)
    .map((m) => Number(m[1]));
  return `RMS-${year}-${String((used.length ? Math.max(...used) : 0) + 1).padStart(3, "0")}`;
}

const rupees = (n) => "₹" + n.toLocaleString("en-IN");
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const nice = (iso) => new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
const isDate = (s) => typeof s === "string" && /^\d{4}-\d{2}-\d{2}$/.test(s);

// ---------- build ----------

const a = args();
const env = readEnv();
const option = OPTIONS[a.option];
if (!option) fail('Choose the Fix Pack with --option diy or --option dfy');
if (!a.client && !a.business) fail('Add the client with --client "Name" and/or --business "Business name"');
const date = a.date || new Date().toISOString().slice(0, 10);
if (!isDate(date)) fail("--date must look like 2026-12-20");
const paid = a.paid === true ? date : a.paid;
if (paid && !isDate(paid)) fail("--paid must look like 2026-12-20");
if (!paid && !env.INVOICE_UPI_ID) fail("Add INVOICE_UPI_ID=yourname@bank to the .env file first (see .env.example).");
const number = a.number || nextNumber(date.slice(0, 4));
const payee = env.INVOICE_PAYEE_NAME || "Chuda Mani Kakarla";
const price = a.founding ? option.founding : option.regular;
const discount = option.regular - price;
const logo = `data:image/png;base64,${fs.readFileSync(LOGO).toString("base64")}`;

const html = `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>${number}</title><style>
@page { size: A4; margin: 0; }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { width: 210mm; min-height: 297mm; font-family: "Segoe UI", Arial, sans-serif; color: #1A2130; font-size: 10.2pt; line-height: 1.45;
  -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.page { position: relative; width: 210mm; height: 297mm; padding: 15mm 16mm; overflow: hidden;
  background: radial-gradient(80mm 60mm at 100% 0%, rgba(125,235,208,.22), transparent 70%), radial-gradient(80mm 60mm at 0% 0%, rgba(255,138,87,.13), transparent 70%), #fff; }
header { display: flex; justify-content: space-between; align-items: flex-start; }
.brand { display: flex; align-items: center; gap: 9px; font-weight: 800; font-size: 17pt; color: #0B1017; }
.brand img { width: 40px; height: 40px; } .brand span { color: #C8431A; }
.doc { text-align: right; }
.doc h1 { font-size: 20pt; letter-spacing: 2px; color: #0B1017; }
.status { display: inline-block; margin-top: 1.5mm; padding: .8mm 3mm; border-radius: 99px; font-size: 8.5pt; font-weight: 800; letter-spacing: 1px; }
.due { background: #FFF1EA; color: #C8431A; } .paid { background: #DDF6EE; color: #0B7A5F; }
.meta { margin-top: 9mm; display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 6mm; }
.label { font-size: 7.6pt; font-weight: 700; letter-spacing: 1.2px; text-transform: uppercase; color: #8A94A3; margin-bottom: 1mm; }
.meta b { color: #0B1017; }
table { width: 100%; margin-top: 10mm; border-collapse: collapse; }
th { text-align: left; font-size: 7.6pt; letter-spacing: 1.2px; text-transform: uppercase; color: #8A94A3; padding: 2mm 0; border-bottom: 1.5px solid #0B1017; }
th.r, td.r { text-align: right; }
td { padding: 3.5mm 0; border-bottom: 1px solid #E3E7EE; vertical-align: top; }
td .item { font-weight: 700; color: #0B1017; } td .detail { font-size: 8.8pt; color: #4A5566; margin-top: 1mm; max-width: 115mm; }
.totals { margin-left: auto; width: 75mm; margin-top: 4mm; }
.totals div { display: flex; justify-content: space-between; padding: 1.3mm 0; }
.totals .grand { margin-top: 1.5mm; padding-top: 2.5mm; border-top: 1.5px solid #0B1017; font-size: 13pt; font-weight: 800; color: #0B1017; }
.gst { text-align: right; font-size: 8.5pt; color: #4A5566; margin-top: 1.5mm; }
.pay { margin-top: 9mm; border-radius: 4mm; padding: 5mm 6mm; }
.pay.todo { background: linear-gradient(135deg, #FFF6F1, #FFEDE4); border: 1px solid rgba(200,67,26,.25); }
.pay.done { background: linear-gradient(135deg, #EFFCF7, #DCF7EE); border: 1px solid rgba(16,150,120,.25); }
.pay h2 { font-size: 11.5pt; color: #0B1017; margin-bottom: 1.5mm; }
.pay .upi { font-size: 13pt; font-weight: 800; color: #0B1017; letter-spacing: .3px; }
.pay p { color: #3A4456; font-size: 9.4pt; } .pay p + p { margin-top: 1mm; }
.terms { margin-top: 8mm; font-size: 8.8pt; color: #4A5566; } .terms ul { padding-left: 4mm; } .terms li + li { margin-top: .8mm; }
footer { position: absolute; left: 16mm; right: 16mm; bottom: 12mm; border-top: 1px solid #E3E7EE; padding-top: 3mm;
  display: flex; justify-content: space-between; font-size: 9pt; color: #4A5566; } footer b { color: #0B1017; }
</style></head><body><div class="page">
<header>
  <div class="brand"><img src="${logo}" alt=""><div>Read<span>MySite</span></div></div>
  <div class="doc"><h1>${paid ? "RECEIPT" : "INVOICE"}</h1>
    <span class="status ${paid ? "paid" : "due"}">${paid ? "PAID" : "PAYMENT DUE"}</span></div>
</header>
<div class="meta">
  <div><p class="label">From</p><b>${esc(payee)}</b><br>ReadMySite${env.INVOICE_CITY ? `<br>${esc(env.INVOICE_CITY)}` : ""}<br>hello@readmysite.in<br>www.readmysite.in</div>
  <div><p class="label">Bill to</p>${a.client ? `<b>${esc(a.client)}</b><br>` : ""}${a.business ? `${a.client ? "" : "<b>"}${esc(a.business)}${a.client ? "" : "</b>"}<br>` : ""}${a.website ? `${esc(a.website)}<br>` : ""}${a.email ? esc(a.email) : ""}</div>
  <div><p class="label">${paid ? "Receipt for invoice" : "Invoice number"}</p><b>${number}</b>
    <p class="label" style="margin-top:3mm">Invoice date</p>${nice(date)}
    ${paid ? `<p class="label" style="margin-top:3mm">Paid on</p>${nice(paid)}` : ""}</div>
</div>
<table><thead><tr><th>Description</th><th class="r">Amount</th></tr></thead><tbody>
  <tr><td><p class="item">${option.name}</p><p class="detail">${option.detail} Delivered within ${option.days} working days of payment and the details we need from you.</p></td><td class="r">${rupees(option.regular)}</td></tr>
  ${discount ? `<tr><td><p class="item">Founding customer discount</p><p class="detail">For our first 10 customers, in return for honest feedback and permission to share the before/after score as a case study (without your name, if you prefer).</p></td><td class="r">−${rupees(discount)}</td></tr>` : ""}
</tbody></table>
<div class="totals">
  <div><span>Subtotal</span><span>${rupees(option.regular)}</span></div>
  ${discount ? `<div><span>Discount</span><span>−${rupees(discount)}</span></div>` : ""}
  <div class="grand"><span>${paid ? "Total paid" : "Total due"}</span><span>${rupees(price)}</span></div>
</div>
<p class="gst">No GST charged: the supplier is not registered under GST.</p>
${paid
  ? `<div class="pay done"><h2>Payment received, thank you</h2><p>Paid by UPI on ${nice(paid)}${a.utr ? `, UPI reference ${esc(a.utr)}` : ""}.</p><p>Your Fix Pack will be delivered within ${option.days} working days.</p></div>`
  : `<div class="pay todo"><h2>How to pay</h2><p>Pay <b>${rupees(price)}</b> by UPI to:</p><p class="upi">${esc(env.INVOICE_UPI_ID)}</p><p>The payment will show the name <b>${esc(payee)}</b>. Please add <b>${number}</b> in the payment note, then reply to our email once paid.</p></div>`}
<div class="terms"><p class="label">Terms</p><ul>
  <li>One-time payment. No monthly fee and no contract.</li>
  <li>Full refund if we don't deliver what's listed above.</li>
  <li>We improve how ready your website is for AI tools. No one can guarantee rankings or mentions in ChatGPT or any other AI tool.</li>
</ul></div>
<footer><div><b>Thank you for choosing ReadMySite.</b> Questions: hello@readmysite.in</div><div>${number}</div></footer>
</div></body></html>`;

fs.mkdirSync(OUT_DIR, { recursive: true });
const base = `${number}${paid ? "-receipt" : ""}${a.business || a.client ? "-" + String(a.business || a.client).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") : ""}`;
const htmlFile = path.join(OUT_DIR, `${base}.html`);
const pdfFile = path.join(OUT_DIR, `${base}.pdf`);
fs.writeFileSync(htmlFile, html);
if (!fs.existsSync(EDGE)) fail(`Saved ${htmlFile}, but Microsoft Edge wasn't found to make the PDF. Open the file and print it to PDF.`);
execFileSync(EDGE, ["--headless", "--disable-gpu", "--no-pdf-header-footer", `--print-to-pdf=${pdfFile}`, `file:///${htmlFile.replace(/\\/g, "/")}`], { stdio: "ignore" });
if (!a.html) fs.unlinkSync(htmlFile); // --html keeps a copy to open in the browser
console.log(`\n${paid ? "Receipt" : "Invoice"} ${number}: ${pdfFile}\n`);
