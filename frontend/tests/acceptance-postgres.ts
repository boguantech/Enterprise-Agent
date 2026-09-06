import { execFileSync } from "node:child_process";

export function dbScalar(query: string, cwd: string): string {
  const host = process.env.ACCEPTANCE_PGHOST;
  const port = process.env.ACCEPTANCE_PGPORT;
  const user = process.env.ACCEPTANCE_PGUSER;
  const database = process.env.ACCEPTANCE_PGDATABASE;
  const password = process.env.ACCEPTANCE_PGPASSWORD;
  if (!host || !port || !user || !database || !password) {
    throw new Error("Golden acceptance must provide ephemeral Compose Postgres runtime connection for DB reread");
  }
  return execFileSync(
    "psql",
    ["-h", host, "-p", port, "-U", user, "-d", database, "-tAc", query],
    { cwd, encoding: "utf8", timeout: 30_000, env: { ...process.env, PGPASSWORD: password } },
  ).trim();
}
