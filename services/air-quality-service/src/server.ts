// Entry point of the container: reads the settings from the environment, opens the pool and listens.
import { buildApp } from "./app.ts";
import { createPool } from "./db.ts";

const url = process.env.DATABASE_URL;
if (!url) {
  console.error("DATABASE_URL is not set (see .env.example)");
  process.exit(1);
}

const pool = createPool(url);
const app = await buildApp({ db: pool });
// A connection that is idle when Postgres restarts or the network fails makes the pool emit
// `error`; without a listener Node ends the process. The pool opens a new connection the next
// time it is asked. Only the code of the error is logged: its message can name the host and the user.
pool.on("error", (error: Error & { code?: string }) => app.log.error({ code: error.code }, "database connection lost"));

for (const signal of ["SIGTERM", "SIGINT"] as const) {
  process.on(signal, () => {
    void app.close().then(() => pool.end()).then(() => process.exit(0));
  });
}

await app.listen({ host: "0.0.0.0", port: Number(process.env.PORT ?? 8000) });
