import os
import sys
import unittest
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_DIR = ROOT / "txt2sql" / "adventure-works-postgres"
GENERATOR_PATH = MODULE_DIR / "generator.py"
sys.path.insert(0, str(MODULE_DIR))

os.environ.setdefault("POSTGRES_PWD", "test")
os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")
os.environ.setdefault("POSTGRES_PORT", "5432")
os.environ.setdefault("POSTGRES_DB", "Adventureworks")
os.environ.setdefault("POSTGRES_USER", "postgres")

spec = importlib.util.spec_from_file_location("generator", GENERATOR_PATH)
if spec is None or spec.loader is None:
    raise ImportError(f"Unable to load generator module from {GENERATOR_PATH}")
generator = importlib.util.module_from_spec(spec)
sys.modules["generator"] = generator
spec.loader.exec_module(generator)


class GeneratorSchemaValidationTests(unittest.TestCase):
    def setUp(self):
        self.retrieved_tables = [
            {
                "schema": "sales",
                "table_name": "salesorderdetail",
                "columns": [
                    "salesorderid (integer)",
                    "productid (integer)",
                    "orderqty (smallint)",
                    "unitprice (numeric)",
                    "unitpricediscount (numeric)",
                ],
            },
            {
                "schema": "sales",
                "table_name": "salesorderheader",
                "columns": ["salesorderid (integer)", "orderdate (timestamp)"],
            },
        ]
        self.edge_prompt = (
            "For each sales territory, return the top 3 products by year-over-year "
            "revenue growth from 2012 to 2013. Include product name, territory name, "
            "units sold in 2012 and 2013, revenue in 2012 and 2013, and growth percent. "
            "Treat products with zero 2012 revenue as null growth (not infinity), keep ties "
            "with dense ranking, and only include territory-product pairs with at least 20 "
            "total order lines across both years."
        )

    def test_validate_sql_references_accepts_valid_query(self):
        sql = (
            "SELECT SUM(sod.orderqty) "
            "FROM sales.salesorderdetail sod "
            "JOIN sales.salesorderheader soh ON soh.salesorderid = sod.salesorderid "
            "WHERE soh.orderdate >= DATE '2013-01-01'"
        )

        generator.validate_sql_references(sql, self.retrieved_tables)

    def test_validate_sql_references_rejects_unknown_column(self):
        sql = (
            "SELECT SUM(sod.quantity) "
            "FROM sales.salesorderdetail sod"
        )

        with self.assertRaises(ValueError) as err:
            generator.validate_sql_references(sql, self.retrieved_tables)

        self.assertIn("Unknown column reference", str(err.exception))
        self.assertIn("sod.quantity", str(err.exception))

    def test_validate_sql_references_rejects_unknown_table(self):
        sql = "SELECT * FROM sales.salesperson sp"

        with self.assertRaises(ValueError) as err:
            generator.validate_sql_references(sql, self.retrieved_tables)

        self.assertIn("Unknown table reference", str(err.exception))
        self.assertIn("sales.salesperson", str(err.exception))

    def test_validate_sql_references_accepts_extract_from_syntax(self):
        sql = (
            "SELECT SUM(sod.orderqty * sod.unitprice * (1 - sod.unitpricediscount)) "
            "FROM sales.salesorderdetail sod "
            "JOIN sales.salesorderheader soh ON soh.salesorderid = sod.salesorderid "
            "WHERE EXTRACT(YEAR FROM soh.orderdate) = 2013"
        )

        generator.validate_sql_references(sql, self.retrieved_tables)

    def test_validate_sql_references_rejects_undefined_cte_alias(self):
        sql = (
            "WITH revenue_2012 AS ("
            "SELECT p.productid, "
            "SUM(sod.orderqty * sod.unitprice * (1 - sod.unitpricediscount)) AS revenue "
            "FROM sales.salesorderdetail sod "
            "JOIN sales.salesorderheader soh ON sod.salesorderid = soh.salesorderid "
            "WHERE EXTRACT(YEAR FROM soh.orderdate) = 2012 "
            "GROUP BY p.productid"
            ") "
            "SELECT * FROM revenue_2012"
        )

        with self.assertRaises(ValueError) as err:
            generator.validate_sql_references(sql, self.retrieved_tables)

        self.assertIn("Unknown alias reference: p.productid", str(err.exception))

    def test_validate_sql_references_rejects_missing_cte_output_column(self):
        sql = (
            "WITH sales_data AS ("
            "SELECT o.salesorderid, od.productid, "
            "SUM(od.orderqty) AS units_sold_2012 "
            "FROM sales.salesorderheader o "
            "JOIN sales.salesorderdetail od ON o.salesorderid = od.salesorderid "
            "GROUP BY o.salesorderid, od.productid"
            "), growth_data AS ("
            "SELECT salesorderid, productid, 1 AS growth_percent FROM sales_data"
            ") "
            "SELECT sd.growth_percent FROM sales_data sd "
            "JOIN growth_data gd ON sd.productid = gd.productid"
        )

        with self.assertRaises(ValueError) as err:
            generator.validate_sql_references(sql, self.retrieved_tables)

        self.assertIn("Unknown column reference: sd.growth_percent (cte sales_data)", str(err.exception))

    def test_validate_sql_semantics_rejects_missing_requested_measures(self):
        sql = (
            "WITH sales_data AS ("
            "SELECT o.territoryid, od.productid, "
            "SUM(CASE WHEN EXTRACT(YEAR FROM o.orderdate) = 2012 THEN od.orderqty * od.unitprice * (1 - od.unitpricediscount) ELSE 0 END) AS revenue_2012, "
            "SUM(CASE WHEN EXTRACT(YEAR FROM o.orderdate) = 2013 THEN od.orderqty * od.unitprice * (1 - od.unitpricediscount) ELSE 0 END) AS revenue_2013 "
            "FROM sales.salesorderheader o "
            "JOIN sales.salesorderdetail od ON o.salesorderid = od.salesorderid "
            "GROUP BY o.territoryid, od.productid"
            ") "
            "SELECT territoryid, productid, revenue_2012, revenue_2013 FROM sales_data"
        )

        with self.assertRaises(ValueError) as err:
            generator.validate_sql_semantics(self.edge_prompt, sql)

        self.assertIn("units sold", str(err.exception).lower())

    def test_validate_sql_semantics_rejects_zero_coalesced_growth(self):
        sql = (
            "WITH growth_data AS ("
            "SELECT territoryid, productid, revenue_2012, revenue_2013, "
            "COALESCE((revenue_2013 - revenue_2012) / NULLIF(revenue_2012, 0), 0) AS growth_percent "
            "FROM some_cte"
            ") SELECT * FROM growth_data"
        )

        with self.assertRaises(ValueError) as err:
            generator.validate_sql_semantics(self.edge_prompt, sql)

        self.assertIn("null growth", str(err.exception).lower())

    def test_validate_sql_semantics_rejects_revenue_based_order_line_threshold(self):
        sql = (
            "WITH ranked_growth AS ("
            "SELECT territoryid, productid, revenue_2012, revenue_2013, units_sold_2012, units_sold_2013, "
            "(revenue_2013 - revenue_2012) / NULLIF(revenue_2012, 0) AS growth_percent "
            "FROM some_cte"
            ") "
            "SELECT * FROM ranked_growth WHERE (revenue_2012 + revenue_2013) >= 20"
        )

        with self.assertRaises(ValueError) as err:
            generator.validate_sql_semantics(self.edge_prompt, sql)

        self.assertIn("order lines", str(err.exception).lower())

    def test_validate_sql_semantics_rejects_missing_requested_names(self):
        sql = (
            "WITH growth_data AS ("
            "SELECT territoryid, productid, units_sold_2012, units_sold_2013, revenue_2012, revenue_2013, "
            "(revenue_2013 - revenue_2012) / NULLIF(revenue_2012, 0) AS growth_percent, total_order_lines "
            "FROM some_cte"
            ") "
            "SELECT territoryid, productid, units_sold_2012, units_sold_2013, revenue_2012, revenue_2013, growth_percent "
            "FROM growth_data WHERE total_order_lines >= 20"
        )

        with self.assertRaises(ValueError) as err:
            generator.validate_sql_semantics(self.edge_prompt, sql)

        self.assertIn("territory name", str(err.exception).lower())
        self.assertIn("product name", str(err.exception).lower())

    def test_validate_sql_semantics_accepts_compliant_query_shape(self):
        sql = (
            "WITH sales_data AS ("
            "SELECT o.territoryid, od.productid, "
            "SUM(CASE WHEN EXTRACT(YEAR FROM o.orderdate) = 2012 THEN od.orderqty ELSE 0 END) AS units_sold_2012, "
            "SUM(CASE WHEN EXTRACT(YEAR FROM o.orderdate) = 2013 THEN od.orderqty ELSE 0 END) AS units_sold_2013, "
            "SUM(CASE WHEN EXTRACT(YEAR FROM o.orderdate) = 2012 THEN od.orderqty * od.unitprice * (1 - od.unitpricediscount) ELSE 0 END) AS revenue_2012, "
            "SUM(CASE WHEN EXTRACT(YEAR FROM o.orderdate) = 2013 THEN od.orderqty * od.unitprice * (1 - od.unitpricediscount) ELSE 0 END) AS revenue_2013, "
            "COUNT(CASE WHEN EXTRACT(YEAR FROM o.orderdate) IN (2012, 2013) THEN od.salesorderid END) AS total_order_lines "
            "FROM sales.salesorderheader o "
            "JOIN sales.salesorderdetail od ON o.salesorderid = od.salesorderid "
            "GROUP BY o.territoryid, od.productid"
            "), growth_data AS ("
            "SELECT territoryid, productid, units_sold_2012, units_sold_2013, revenue_2012, revenue_2013, "
            "(revenue_2013 - revenue_2012) / NULLIF(revenue_2012, 0) AS growth_percent, total_order_lines "
            "FROM sales_data"
            ") "
            "SELECT territoryid, productid, 'Northwest' AS territory_name, 'Road-150' AS product_name, "
            "units_sold_2012, units_sold_2013, revenue_2012, revenue_2013, growth_percent "
            "FROM growth_data WHERE total_order_lines >= 20"
        )

        generator.validate_sql_semantics(self.edge_prompt, sql)

    def test_clean_llm_output_normalizes_unicode_comparators(self):
        cleaned = generator.clean_llm_output("SELECT * FROM foo WHERE rank ≤ 3 AND score ≥ 10")

        self.assertIn("<=", cleaned)
        self.assertIn(">=", cleaned)


if __name__ == "__main__":
    unittest.main()
