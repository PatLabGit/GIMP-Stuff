# Calendar for GIMP 3.2.8 — User Guide

## Before you start

**Tip: Use a selection to control where the calendar is placed.**

If you want to include a calendar alongside a photograph, drawing or other artwork, first make a selection in the area where you want the calendar to appear.

The calendar will adapt to the selected area instead of using the entire image. This is especially useful when designing posters, greeting cards, invitations or other compositions.

If no selection is active, the calendar uses the full drawable area.

Both Calendar Month and Calendar Year support selections.

To run the script, go to:

**Filters → Render → Calendar**

Choose either **Calendar Month** or **Calendar Year**.

---

# 1. Calendar Month

Creates a calendar for one selected month.

### Options

| Option | Description |
|---|---|
| **Calendar language** | Select the language used for month names and weekday names. Available languages: English, Deutsch, Italiano, Español, Français, Magyar, Polski, Українська, Srpski (latinica), Српски (ћирилица), Hrvatski, Slovenščina, Македонски, Svenska, Русский, Català, Português, Nederlands, 日本語, 繁體中文（台灣 ) |
| **Month** | Choose the month to generate. |
| **Year** | Enter the calendar year. Supported range: 1753–2099. |
| **Add the Month Year on top** | Adds the month name and year above the calendar. Uncheck it to remove this heading. |
| **Sunday is the first day of the week** | Check this option to start the week on Sunday instead of Monday. |
| **Day naming format** | Choose weekday abbreviations: 1 letter, 2 letters or 3 letters. |
| **Date Grid layout** | Choose how weeks are arranged when a month needs six calendar rows. See the layout explanations below. |
| **Text font (for days names)** | Select the font used for weekday names and the optional month/year heading. |
| **Number font (for the dates)** | Select the font used for the date numbers. |
| **Font Size (% of maximum space in a cell)** | Adjust the size of the date numbers inside the calendar cells. |
| **Right Justify** | Aligns one-digit dates with two-digit dates for a cleaner column layout. |
| **Grid border width** | Set the thickness of the calendar grid lines. Set to 0 to remove the grid. |
| **Grid border color** | Choose the color of the calendar grid lines. |
| **Date Position in a cell** | Choose where the date numbers appear inside each cell. |

### Date Position

Available positions:

- Top-left, top-center, top-right
- Left-center, center, right-center
- Bottom-left, bottom-center, bottom-right

This lets you position the dates to suit your design.

---

# 2. Calendar Year

Creates a complete calendar containing all twelve months.

### Options

| Option | Description |
|---|---|
| **Calendar language** | Select the language used for month names and weekday names. |
| **Year** | Enter the calendar year. Supported range: 1753–2099. |

| **Columns** | Choose how many month columns to display. The default is 4. Do not use 12. |
| **Padding (% space/banner between rows)** | Adjust the space allocated around the month names and between calendar rows. More padding gives the month names more room, but makes the calendar grids smaller. |
| **Add the year on the top** | Adds the year as a heading above the complete calendar. Uncheck it to remove the heading. |
| **Sunday is the first day of the week** | Check this option to start the week on Sunday instead of Monday. |
| **Day naming format** | Choose weekday abbreviations: 1 letter, 2 letters or 3 letters. |
| **Date Grid layout** | Choose how weeks are arranged when a month needs six calendar rows. |
| **Text font (for days and months names)** | Select the font used for weekday names, month names and the optional year heading. |
| **Number font (for the dates)** | Select the font used for the date numbers. |
| **Font Size (% of maximum space in a cell)** | Adjust the size of the date numbers inside the calendar cells. |
| **Right Justify** | Aligns one-digit dates with two-digit dates for a cleaner column layout. |
| **Grid border width** | Set the thickness of the calendar grid lines. Set to 0 to remove the grid. |
| **Grid border color** | Choose the color of the calendar grid lines. |
| **Date Position in a cell** | Choose where the date numbers appear inside each cell. |

### Columns

The default is **4 columns**, producing a familiar arrangement of four months per row and three rows in total.

You can change the number of columns to create different calendar layouts.

**Important:** Do not use 12 columns.

### Padding

Padding controls the space allocated to month names and the separation between calendar rows.

- Increase padding to give month names more room.
- Decrease padding to make the calendar grids larger.

Experiment with this setting to find the best balance for your image.

---

## Calendar Year: choosing a range of months (added 24h later)

You can generate a full year or only a few months.

Menu: **Filters > Render > Calendar > Calendar Year**

### Options

| Option | What it does |
|---|---|
| **Year** | Year of the first month in your calendar |
| **Start month:** | First month to generate |
| **End month:** | Last month to generate (included) |
| **Columns** | Number of months side by side |

By default, Start month is January and End month is December, which gives a full year. In the End month list, December appears first.

### Ranges across two years

If the end month comes before the start month, the calendar continues into the next year.

Example: **Year** 2027, **Start month** November, **End month** April gives:

- November and December 2027
- January to April 2028

With **Add the year on the top** checked, the heading reads **2027 - 2028**.

To generate a single month with this tool, pick the same month as start and end.

### Suggested column settings

| Months | Columns | Layout (columns × rows) |
|---|---|---|
| 3 | 3 | 3 × 1 |
| 4 | 2 | 2 × 2 |
| 6 | 3 | 3 × 2 |
| 12 | 4 | 4 × 3 |

The grids stretch to fill the available space. A wide image or selection suits a single row, and a tall one suits a single column. If you ask for more columns than there are months, the script uses one column per month.

---

# 3. Date Grid Layout — Both Modes

There are four available layouts:

| Layout | Description |
|---|---|
| **Allow 6-week span** | Allows a month to use six calendar rows when necessary. |
| **Force 6-week span** | Forces the calendar to use six rows. |
| **Wrap Week 6 to Week 1** | Moves the sixth week into the first week row. |
| **Wrap Week 6 to Week 5** | Moves the sixth week into the fifth week row. |

These options let you control the appearance and arrangement of the calendar grid.

---

# 4. Useful Design Tips

- **For a calendar beside a photograph:** Make a selection in the area reserved for the calendar before running the script.
- **For a clean, minimalist calendar:** Use a border width of 0 and choose a suitable date position.
- **For a compact calendar:** Use shorter weekday names and adjust the date font size.
- **For a complete yearly overview:** Start with 4 columns and adjust padding to suit your available space.
- **For a consistent appearance:** Use the same text font for month names and weekday names, and choose a complementary number font.

## Important note about years above 2050

If the script reports an error when generating a year above 2050, add or subtract one year, run the script, and then run it again with the year you originally wanted.

### Troubleshooting

- **The dialog shows odd values after updating the script:** click **Reset**.
- **The calendar appears based on the wrong layer:** click the layer you want in the **Layers** tab before running the script. This matters if a channel or layer mask was active.

Enjoy creating your calendars!
