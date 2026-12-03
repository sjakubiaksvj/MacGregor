# Data guide

> **This is dummy data, made up for this assignment. It is not MacGregor data: every company, person, ship and number in it is invented.**

The data is seven raw CSV files in `csv/` (UTF-8, comma-separated, with a header row), one per table. The dummy extract is dated **15 Nov 2026** and covers quotes created from January 2023 to October 2026.

It is built to look and behave like an export from our systems: SAP holds the quotes and orders, Salesforce holds the opportunity status and loss reason, and a ship registry holds the vessels.

## How the files connect

```
quote_lines ──customer_name──> customers ──sap_customer_id──> account_classification
     │  ──imo_number──> vessels ──imo_number──> installed_equipment
     │  ──material_number + plant──> stock
     └──plant──> plants
```

## quote_lines.csv: one row per quote line (74,329 rows)

A quote (`quotation_number`) has one or more lines. A quote-level field, such as status or customer, repeats on every line of the quote.

| Column | Meaning |
|---|---|
| `quotation_number` | SAP quote number |
| `line_item` | Line number within the quote (10, 20, 30, …) |
| `creation_date` | Date the quote was created in SAP |
| `valid_to` | Last day the offer is valid |
| `customer_name` | Customer the quote was sent to, as written on the quote |
| `imo_number` | The ship the parts are for (IMO number) |
| `equipment_number` | The MacGregor equipment on that ship the parts are for |
| `material_number`, `material_description` | The part. `FREIGHT`, `HANDLING` and `DOC` are charges, not parts |
| `quantity` | Quantity quoted |
| `net_price_eur` | Our net price per unit, in EUR |
| `net_value_eur` | Net value of the line (price × quantity), in EUR |
| `global_base_price_eur` | The part's global base (list) price per unit, where one exists |
| `opportunity_status` | Salesforce status of the quote's opportunity |
| `open_flag` | SAP: `Open QT` or `Closed QT` |
| `loss_reason` | Salesforce loss reason, picked by the salesperson |
| `rejection_reason` | SAP rejection code on the line, e.g. `Y1 Price too high` |
| `plant` | The sales office that made the quote |
| `sales_group` | The team within the sales office |
| `service_package` | Product line: spare parts, express spare parts, service package or compressors |
| `customer_request_date` | When the customer asked for the quote, where it was logged |
| `sales_order_number`, `sales_order_date`, `sales_order_value_eur` | Filled when the line became an order |

## customers.csv: SAP customer master (240 rows)

| Column | Meaning |
|---|---|
| `sap_customer_id` | SAP customer number |
| `customer_name` | Name in SAP |
| `country` | Country |
| `account_group` | Ship owner, ship manager, shipyard or distributor |

## account_classification.csv: key-account classification (151 rows)

Only classified accounts are listed. A customer that is not here is unclassified.

| Column | Meaning |
|---|---|
| `sap_customer_id` | SAP customer number |
| `account_name` | Account name |
| `customer_classification` | `A - MacGregor Priority Account`, `B - Grow Account`, `C - Recurring Account` or `D - Account` |
| `top_parent_account` | The group the customer belongs to |
| `key_account_manager` | The account manager for the group |

## vessels.csv: ship registry (1,376 rows)

| Column | Meaning |
|---|---|
| `imo_number` | IMO number |
| `vessel_name` | Ship name |
| `ship_type`, `ship_type_detail` | Ship type, at two levels of detail |
| `build_year` | Year the ship was built |
| `deadweight_t` | Deadweight in tonnes |
| `ship_manager` | Company that manages the ship |

## installed_equipment.csv: MacGregor equipment on each ship (5,785 rows)

| Column | Meaning |
|---|---|
| `imo_number` | The ship |
| `equipment_number` | The equipment unit |
| `equipment_type` | Hatch cover, deck crane, RoRo ramp, air compressor, … |
| `year_installed` | Year the equipment was installed |

## stock.csv: unrestricted stock per part and sales office (25,361 rows)

| Column | Meaning |
|---|---|
| `material_number` | The part |
| `plant` | The sales office's warehouse |
| `unrestricted_qty` | Quantity in stock |
| `snapshot_date` | The date of the stock figure |

## plants.csv: sales offices (8 rows)

`plant`: the code. `plant_name`: the office.

## hypotheses.csv

The 16 beliefs, written the way the sales organisation wrote them.
