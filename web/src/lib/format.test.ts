import { describe, expect, it } from "vitest";
import { calm, companyName, daysBetween, marketFromPath, money, people, personName, searchWords, shortDate, type Buy } from "./format";
import { toWeeks } from "./weeks";

const buy = (person: string, date: string, value = 100): Buy => ({
  person, name: person, title: null, role: "director", date, shares: 1, price: value, value, url: "",
});

describe("format", () => {
  it("counts days across months and clock changes", () => {
    expect(daysBetween("2026-02-27", "2026-03-02")).toBe(3);
    expect(daysBetween("2026-10-30", "2026-11-06")).toBe(7);
  });
  it("shows each currency with its own symbol", () => {
    expect(money(901_399_950, "NGN")).toBe("₦901.4M");
    expect(money(1_531_709, "USD")).toBe("$1.5M");
  });
  it("never moves a date by a day", () => expect(shortDate("2026-12-02")).toBe("Dec 2"));
  it("only calms text that shouts", () => {
    expect(calm("TITI OMISORE-ADE")).toBe("Titi Omisore-Ade");
    expect(calm("McDonald Jane")).toBe("McDonald Jane");
    expect(calm("CEO")).toBe("CEO");
  });
  it("finds the market from the address", () => {
    expect(marketFromPath("nigeria")).toBe("NG");
    expect(marketFromPath("france")).toBeUndefined();
  });
  it("cleans company names", () => {
    expect(companyName("KINETA, INC./DE")).toBe("Kineta, Inc.");
    expect(companyName("GOODYEAR TIRE & RUBBER CO /OH/")).toBe("Goodyear Tire & Rubber Co");
    expect(companyName("SCHWAB CHARLES CORP")).toBe("Charles Schwab Corp");
  });
  it.each([
    ["DOE JANE A JR", "Jane A Doe Jr"],
    ["DE LA VEGA RAFAEL", "Rafael De La Vega"],
    ["Van Horn R. Lawrence", "R. Lawrence Van Horn"],
    ["SMITH JOHN III", "John Smith III"],
    ["BROADWOOD PARTNERS, L.P.", "Broadwood Partners, L.P."],
    ["667, L.P.", "667, L.P."],
  ])("puts the first name first: %s", (filed, shown) => expect(personName(filed, "US")).toBe(shown));
  it("leaves Nigerian names in the order they were filed", () => expect(personName("Tony Elumelu", "NG")).toBe("Tony Elumelu"));
  it("drops Mr. and Mrs.", () => expect(personName("Mr. Ayush Kumar", "NG")).toBe("Ayush Kumar"));
});

describe("people", () => {
  it("counts people, not purchases, on their first day", () => {
    const result = people([buy("B", "2026-01-03"), buy("A", "2026-01-02", 50), buy("A", "2026-01-01")], "NG");
    expect(result.map((p) => [p.person, p.date, p.value])).toEqual([["A", "2026-01-01", 150], ["B", "2026-01-03", 100]]);
  });
});

describe("toWeeks", () => {
  const cluster = (start: string, n: number) => ({ slug: start, market: "NG" as const, company: "X PLC", start, people: n, total: 1e6, currency: "NGN" });
  it("starts weeks on Monday and keeps the empty ones", () => {
    const weeks = toWeeks([cluster("2023-01-08", 3), cluster("2023-01-16", 4), cluster("2022-12-30", 9)]);
    expect(weeks.map((w) => [w.start, w.people])).toEqual([["2023-01-02", 3], ["2023-01-09", 0], ["2023-01-16", 4]]);
    expect(weeks[0].companies[0].href).toBe("/nigeria/2023-01-08");
  });
  it("copes with no clusters", () => expect(toWeeks([])).toEqual([]));
});

it("splits a search into words, and treats % and _ as plain characters", () => {
  expect(searchWords("  Charles  schwab ")).toEqual(["Charles", "schwab"]);
  expect(searchWords("100%_\\")).toEqual(["100\\%\\_\\\\"]);
  expect(searchWords("   ")).toEqual([]);
});
