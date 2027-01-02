/**
 * Links stay in the environment the site is built for (hooks/environment_links.py).
 * Builds the staging site into a folder of its own, leaving site/build alone:
 *
 *   node --test site/tests/environment_links.test.mjs
 */
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const PRODUCTION = /<a\b[^>]*?\bhref="?https:\/\/(app\.)?gitgrit\.dev(?=["/?#>\s])/;

function build(env) {
  const dir = mkdtempSync(path.join(tmpdir(), "gitgrit-site-"));
  execFileSync("uv", ["run", "--project", "site", "mkdocs", "build", "-q", "-f", "site/mkdocs.yml", "-d", dir], {
    cwd: root,
    env: { ...process.env, ...env },
  });
  return dir;
}

test("a staging build links only to staging", () => {
  const dir = build({
    DOCS_APP_URL: "https://app-staging.gitgrit.dev",
    DOCS_SITE_URL: "https://staging.gitgrit.dev",
    DOCS_IS_STAGING: "true",
  });
  try {
    const pages = readdirSync(dir, { recursive: true }).filter((file) => file.endsWith(".html"));
    assert.ok(pages.length > 20);
    for (const page of pages) {
      assert.doesNotMatch(readFileSync(path.join(dir, page), "utf8"), PRODUCTION, page);
    }
    assert.match(readFileSync(path.join(dir, "index.html"), "utf8"), /href="?https:\/\/app-staging\.gitgrit\.dev/);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test("without the variables the links go to production", () => {
  const home = readFileSync(path.join(root, "site/build/index.html"), "utf8");
  assert.match(home, /href="?https:\/\/app\.gitgrit\.dev/);
  assert.doesNotMatch(home, /staging\.gitgrit\.dev/);
});
