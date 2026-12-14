process.env.TZ = "Asia/Kolkata";   // the arena is in India - set this before any Date is used
const test = require("node:test");
const assert = require("node:assert");
const q = require("../static/quote.js");

test("slotLabel shows 12 PM for noon", () => {
  assert.strictEqual(q.slotLabel(12), "12 PM");
});

test("buildQuoteUrl uses the quote API parameter names", () => {
  assert.strictEqual(
    q.buildQuoteUrl(1, "2026-12-12", 18, 2),
    "/api/quote?court_id=1&date=2026-12-12&start_hour=18&hours=2"
  );
});

test("quoteSummary uses the API total for a two-hour quote", () => {
  assert.strictEqual(
    q.quoteSummary({
      lines: [{ hour: 18, rate: 1600 }, { hour: 19, rate: 1600 }],
      subtotal: 3200,
      gst: 576,
      total: 3776,
    }),
    "2 hours: ₹3,200 + GST ₹576 = ₹3,776"
  );
});

test("todayISO returns the Indian date after the UTC day boundary", () => {
  assert.strictEqual(
    q.todayISO(new Date("2026-12-12T20:00:00Z")),
    "2026-12-13"
  );
});

// AI-assisted: OpenAI Codex.
test("quoteSummary formats a single-hour quote", () => {
  assert.strictEqual(
    q.quoteSummary({ lines: [{ hour: 19, rate: 375 }], subtotal: 375, gst: 68, total: 443 }),
    "1 hour: ₹375 + GST ₹68 = ₹443"
  );
});

test("formatRupees uses Indian digit grouping", () => {
  assert.strictEqual(q.formatRupees(1234567), "₹12,34,567");
});

test("todayISO changes dates at IST midnight", () => {
  assert.strictEqual(q.todayISO(new Date("2026-12-12T18:29:59Z")), "2026-12-12");
  assert.strictEqual(q.todayISO(new Date("2026-12-12T18:30:00Z")), "2026-12-13");
});

test("todayISO handles IST year rollover", () => {
  assert.strictEqual(q.todayISO(new Date("2026-12-31T20:00:00Z")), "2027-01-01");
});

test("slotLabel formats evening hours", () => {
  assert.strictEqual(q.slotLabel(18), "6 PM");
});
