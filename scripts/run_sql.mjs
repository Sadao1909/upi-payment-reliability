import { readFile, writeFile } from "node:fs/promises";
import { performance } from "node:perf_hooks";
import { PGlite } from "@electric-sql/pglite";

const source = new URL("../", import.meta.url);
const read = (path) => readFile(new URL(path, source), "utf8");
const db = new PGlite();
const run = async (sql) => (await db.query(sql)).rows;
const copy = async (table, path) => {
  const csv = await read(path);
  await db.query(
    `COPY ${table} FROM '/dev/blob' WITH (FORMAT csv, HEADER true)`,
    [],
    { blob: new Blob([csv]) },
  );
};
try {
  await db.exec(await read("sql/01_schema.sql"));
  await copy("merchants", "data/generated/merchants.csv");
  await copy("transactions", "data/generated/transactions.csv");
  await copy("npci_benchmark", "data/npci_aug2025.csv");
  for (const path of ["sql/02_cleaning.sql", "sql/03_analysis.sql"]) {
    await db.exec(await read(path));
  }
  await db.exec("ANALYZE;");
  const query = "SELECT * FROM transactions WHERE merchant_id = 30 AND elapsed >= 3000000 ORDER BY elapsed, transaction_id";
  const measure = async () => {
    const times = [];
    await run(query);
    for (let iteration = 0; iteration < 7; iteration += 1) {
      const start = performance.now();
      await run(query);
      times.push(performance.now() - start);
    }
    return {
      median_ms: times.sort((a, b) => a - b)[3],
      plan: (await run(`EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ${query}`))[0]["QUERY PLAN"],
    };
  };
  const unindexed = await measure();
  await db.exec("CREATE INDEX transactions_merchant_order ON transactions (merchant_id, elapsed, transaction_id); ANALYZE transactions;");
  const indexed = await measure();
  const results = {
    engine: (await run("SELECT version() AS engine"))[0].engine,
    invalid_retries: (await run("SELECT COUNT(*) AS count FROM invalid_retries"))[0].count,
    reliability: await run("SELECT * FROM reliability ORDER BY grouping_mask, bank_name, city, hour, week"),
    reasons: await run("SELECT * FROM failure_breakdown ORDER BY failure_reason"),
    events: await run("SELECT * FROM risk_events ORDER BY merchant_id, elapsed, transaction_id"),
    matched_pairs: await run("SELECT * FROM matched_pairs ORDER BY size_tier, week, pair_rank"),
    scenarios: await run("SELECT * FROM recovery_scenarios ORDER BY rate"),
    payments: (await run("SELECT * FROM payment_summary"))[0],
    npci: (await run("SELECT * FROM npci_summary"))[0],
    benchmark: { query, iterations: 7, unindexed, indexed },
  };
  await writeFile(
    new URL("data/generated/postgres.json", source),
    JSON.stringify(results, (_key, value) => typeof value === "bigint" ? String(value) : value, 2),
  );
  console.log(`Verified SQL on ${results.engine}`);
} finally {
  await db.close();
}
