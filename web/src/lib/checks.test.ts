import { describe, expect, it } from "vitest";
import { checks, health, priceFall, runway, whoBought, whoSold, type Figures, type Sale } from "./checks";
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

it("leaves out every question it can't answer", () => {
  const bare = { market: "US" as const, currency: "USD", buys: [buy("A", "ceo")], sales: null, fall: null, figures: null, report: null };
  expect(checks(bare, today).map((c) => c.question)).toEqual(["Who bought?"]);
  const report = { form: "10-K", filed: "2026-03-01", url: "https://example.org#risks", risks: false };
  expect(checks({ ...bare, report }, today)[1].answer).toContain("don’t have to list their risks");
});
