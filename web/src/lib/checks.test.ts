import { describe, expect, it } from "vitest";
import { checks, glance, habits, health, price, priceFall, reliable, runUp, runway, whatHappened, whoBought, whoOwns, whoSold, type Checkable, type Figures, type Sale } from "./checks";
import type { Buy } from "./format";

const buy = (person: string, role: Buy["role"]): Buy => ({ person, name: person, title: null, role, date: "2026-01-02", shares: 1, price: 1, value: 1, url: "" });
const sale = (person: string, value: number, planned: boolean | null): Sale => ({ person, name: person, title: null, planned, value, from: "2026-01-02", to: "2026-01-02", url: "" });
const today = new Date("2026-12-27");
const figures: Figures = {
  currency: "USD", day: "2026-09-30", year: "2025-12-31", profit: -65_400_000, profit_before: -57_700_000,
  sales: 1_400_000, sales_before: 3_400_000, cash: 4_700_000, owes: 23_900_000, cash_flow: -5_300_000,
};

describe("whoBought", () => {
  it("counts people, not purchases", () => {
    expect(whoBought([buy("A", "ceo"), buy("A", "ceo"), buy("B", "cfo"), buy("C", "director"), buy("D", "director")], "US")).toBe(
      "The chief executive, the finance chief and 2 directors.");
  });
  it("only says 'other' when a chief is named first", () => {
    expect(whoBought([buy("A", "executive"), buy("B", "executive"), buy("C", "director")], "US")).toBe("2 executives and one director.");
    expect(whoBought([buy("A", "cfo"), buy("B", "executive")], "US")).toBe("The finance chief and another executive.");
  });
});

describe("whoSold", () => {
  it("separates scheduled sales", () => {
    expect(whoSold([sale("A", 2e6, true), sale("A", 1e6, false), sale("B", 1e6, false)], "USD")).toBe(
      "2 insiders sold $4M of shares within 30 days. $2M of it was scheduled in advance.");
    expect(whoSold([sale("A", 2e6, true)], "USD")).toContain("One insider sold $2M of shares within 30 days. All of it was scheduled");
  });
  it("doesn't claim to know when the filing is silent", () => {
    expect(whoSold([sale("A", 2e6, null)], "USD")).toContain("don’t say");
    expect(whoSold([sale("A", 2e6, null), sale("B", 1e6, false)], "USD")).toBe("2 insiders sold $3M of shares within 30 days.");
  });
  it("says so when nobody sold", () => expect(whoSold([], "USD")).toContain("no insider sales"));
});

describe("health", () => {
  it("reads like a sentence", () => {
    expect(health(figures)).toBe(
      "Sales were $1.4M in the year to Dec 31, 2025, down from $3.4M. It lost $65.4M, up from $57.7M. On Sep 30, 2026 it had $4.7M in cash and owed $23.9M in total.");
  });
  it("handles a loss turning into a profit, and no sales", () => {
    expect(health({ currency: "USD", day: "2025-12-31", year: "2025-12-31", profit: 5e6, profit_before: -2e6 })).toBe(
      "It made a profit of $5M in the year to Dec 31, 2025, after a loss of $2M the year before.");
  });
  it("never shows pesos as dollars", () => expect(health({ ...figures, currency: "MXN" })).toContain("MXN 1.4M"));
  it("says nothing when there is nothing", () => expect(health({ currency: "USD", day: "2025-12-31" })).toBeUndefined());
});

describe("runway", () => {
  it("divides the cash by what a month uses", () => expect(runway(figures, today)).toContain("lasts about 10 months from Sep 30, 2026"));
  it("copes with almost no cash and with plenty", () => {
    expect(runway({ ...figures, cash: 1000 }, today)).toContain("less than a month");
    expect(runway({ ...figures, cash: 16e6 }, today)).toContain("about 3 years");
  });
  it("knows a business that brings cash in", () => expect(runway({ ...figures, cash_flow: 2e6 }, today)).toContain("brought in $2M more cash"));
  it("stays quiet on old or missing numbers", () => {
    expect(runway({ ...figures, day: "2024-09-30" }, today)).toBeUndefined();
    expect(runway({ ...figures, cash: undefined }, today)).toBeUndefined();
  });
});

describe("priceFall", () => {
  const fall = { high: 17.5, on: "2025-06-18", paid: 1.18, below: 0.9325 };
  it("rounds the fall down, because it says 'at least'", () => expect(priceFall(fall)).toContain("at least 93% below"));
  it("says when there was no real fall", () => expect(priceFall({ ...fall, below: 0.03 })).toContain("close to the highest price"));
});

describe("runUp", () => {
  it("sets the change beside the typical company", () =>
    expect(runUp({ change: 0.2752, usual: -0.0685, to: "2026-11-30" })).toBe("The price rose 28% in the year to Nov 30, 2026, while the typical US-listed company fell 7%."));
  it("doesn't call a hair's breadth a rise", () => expect(runUp({ change: 0.004, usual: 0.1, to: "2026-11-30" })).toContain("The price barely moved"));
});

describe("habits", () => {
  it("counts buyers, and says when it is everyone", () => {
    expect(habits({ habit: 2, first: 1, again: 1 })).toBe(
      "Yes, for 2 of the 4. They bought in the same month in each of the two years before, so it may be routine. For 1 of the 4, this is the first purchase since our records start in January 2023.");
    expect(habits({ habit: 0, first: 3, again: 0 })).toContain("For all 3, this is the first purchase");
    expect(habits({ habit: 0, first: 0, again: 3 })).toBe("It doesn’t look like it. Nobody here buys in the same month every year.");
  });
});

describe("price", () => {
  const value = { price: 10, on: "2026-11-30", worth: 5e9, to_profit: 14.4, to_sales: 2.13, usual: { to_profit: 12, to_sales: 1.4 }, lender: false };
  it("compares with profit when there is one", () =>
    expect(price(value, { ...figures, profit_12m: 3e8 })).toBe(
      "At $10.00 a share on Nov 30, 2026, the whole company was valued at $5B. That is 14 times its profit over the last 12 months. The typical company in our list is at 12 times."));
  it("falls back to sales after a loss, and says why", () => {
    const answer = price({ ...value, to_profit: undefined }, { ...figures, profit_12m: -1 });
    expect(answer).toContain("2.1 times its sales");
    expect(answer).toContain("It made a loss");
  });
  it("warns when a profit looks like a one-off", () => expect(price({ ...value, to_profit: 0.4 }, { ...figures, profit_12m: 9e9 })).toContain("one-off"));
  it("doesn't call missing numbers a loss", () => expect(price({ ...value, to_profit: undefined }, figures)).toBeUndefined());
  it("says nothing without a price", () => expect(price({ lender: false, earned: 3 }, figures)).toBeUndefined());
});

describe("reliable", () => {
  it("counts good years and compares the return", () =>
    expect(reliable({ ...figures, good_years: [4, 5] }, { lender: false, earned: 6.2, usual_earned: -3 })).toBe(
      "It made a profit in 4 of its last 5 years. Over the last 12 months it earned $6.20 for every $100 of what it owns. The typical company in our list lost $3.00."));
  it("says nothing when there is nothing", () => expect(reliable(figures, null)).toBeUndefined());
});

describe("whatHappened", () => {
  const item = (kind: "results" | "accounts") => ({ kind, date: "2026-11-01", url: "" });
  it("names each kind once, most serious first", () =>
    expect(whatHappened({ since: "2026-09-30", items: [item("results"), item("results"), item("accounts")] })).toBe(
      "Since Sep 30, 2026 it said some of its past accounts can’t be relied on and reported its results."));
  it("says when it was quiet", () => expect(whatHappened({ since: "2026-09-30", items: [] })).toContain("nothing major"));
});

it("leaves out investors who sold down, and a stake in one class of shares", () => {
  const owner = (name: string, percent: number) => ({ name, percent, filed: "2026-11-01", url: "" });
  expect(whoOwns([owner("SMALL FUND LP", 5.36), owner("Gone", 0), owner("Family Class B", 99.99), owner("Big Fund", 11.24)])).toBe("We found 2 investors who reported owning 5% or more. The largest is Big Fund, with 11.2%.");
});

it("leaves out every question it can't answer, and every empty group", () => {
  const bare: Checkable = { market: "US", currency: "USD", ticker: null, buys: [buy("A", "ceo")], sales: null, fall: null, figures: null, report: null, runUp: null, habit: null, news: null, owners: null, value: null };
  expect(checks(bare, today).map((g) => [g.title, g.checks.map((c) => c.question)])).toEqual([["The insiders", ["Who bought?"]]]);
  const report = { form: "10-K", filed: "2026-03-01", url: "https://example.org#risks", risks: false };
  expect(checks({ ...bare, report }, today)[1].checks[0].answer).toContain("don’t have to list their risks");
});

it("sums the page up in three lines, and drops the ones it can't answer", () => {
  const bare: Checkable = { market: "US", currency: "USD", ticker: null, buys: [], sales: null, fall: null, figures: null, report: null, runUp: null, habit: null, news: null, owners: null, value: null };
  expect(glance(bare, today)).toEqual([]);
  const full = { ...bare, habit: { habit: 2, first: 1, again: 1 }, fall: { high: 10, on: "2026-01-20", paid: 7.7, below: 0.236 }, figures: { ...figures, profit_12m: -4.3e8 } };
  expect(glance(full, today).map((g) => g.text)).toEqual(["2 of 4", "At least 23% below the year’s high", "Lost $430M"]);
  expect(glance({ ...full, habit: { habit: 9, first: 0, again: 0 } }, today)[0].text).toBe("All 9");
  expect(glance(full, new Date("2029-01-01"))).toHaveLength(2); // old figures say nothing about the last 12 months
});
