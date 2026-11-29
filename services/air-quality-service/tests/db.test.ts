import { expect, test } from "vitest";
import { createPool } from "../src/db.ts";

test("the pool is small, gives up waiting after 5 seconds and the server cuts a query at 5 seconds", async () => {
  // A pool connects only when it is asked something: nothing is opened here.
  const pool = createPool("postgresql://reader:pw@db:5432/aireuskadi");

  expect(pool.options.max).toBe(5);
  expect(pool.options.connectionTimeoutMillis).toBe(5000);
  expect(pool.options.options).toContain("-c statement_timeout=5000");
  expect(pool.options.options).toContain("-c default_transaction_read_only=on");
  await pool.end();
});
