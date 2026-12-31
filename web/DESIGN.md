# Design

**Idea:** the skyline shows how much buying there was. The folder shows who did it.

## Colours
| Name | Value | Used for |
|---|---|---|
| Petrol | `#10272a` | Page ground, and text on the folder |
| Orange | `#ff7a3c` | Insiders buying together: the bars and the clip. Also the one main button on the home page |
| Manila | `#e2c085` (inactive tabs `#bd9a5f`) | The folder |
| Paper `#fbfaf6`, chalk `#e9f0ee`, haze `#b7c8c5` | | Neutrals: sheets, light text, quiet text |

## Type
Schibsted Grotesk for everything. Courier Prime only for the values on a report sheet, as if typed. It has no naira sign, so currency signs use Schibsted.

## Motion
- Bars rise once, left to right, when the home page opens.
- Reports arrive clipped, then spread out once. Nothing to press.
- All of it is `transform` and `opacity`, easing `cubic-bezier(0.22, 1, 0.36, 1)`. Visitors who asked for less motion see the finished picture.

## Rules
- One bar is one week and one stripe is one insider, 3px tall. Phones use solid bars.
- White marks the chosen week. No other use of white bars.
- The home page opens on the latest week.
- Search sits in the header of every page. Its words live in the address.
- A company page starts with up to three short answers. The full questions come after the reports.
- One filled button per page. Everything else is an underlined link.
- Straight edges only. No gradients, glows, badges or rounded cards.
