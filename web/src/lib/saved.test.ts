import { expect, it } from "vitest";
import { add, MOST, parse, remove, replace, type Saved } from "./saved";

const entry = (key: string, slug = key): Saved => ({ key, slug, href: `/united-states/${slug}`, name: key, people: 3, total: "$1M", end: "Dec 1, 2026" });

it("keeps one entry per company, newest first", () => {
  expect(add([entry("a"), entry("b")], entry("b", "b2")).map((e) => e.slug)).toEqual(["b2", "a"]);
  expect(add(Array.from({ length: MOST }, (_, i) => entry(String(i))), entry("new"))).toHaveLength(MOST);
});

it("updates a company without moving it, and removes only the one asked", () => {
  expect(replace([entry("a"), entry("b")], entry("b", "b2")).map((e) => e.slug)).toEqual(["a", "b2"]);
  expect(remove([entry("a"), entry("b")], "a").map((e) => e.key)).toEqual(["b"]);
});

it("treats damaged or unsafe storage as nothing saved", () => {
  expect(parse(null)).toEqual([]);
  expect(parse("{oops")).toEqual([]);
  expect(parse(JSON.stringify([null, 5, { ...entry("a"), href: "javascript:alert(1)" }, { ...entry("a"), href: "//evil.example" }, entry("b")])).map((e) => e.key)).toEqual(["b"]);
});
