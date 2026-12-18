import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { scanStaged, scanWorkingTree } from "../scripts/privacy/privacy-gate.mjs";

test("the privacy scan reads filenames that Git normally quotes", (t) => {
  const root = mkdtempSync(join(tmpdir(), "router-privacy-"));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const git = (...args) => execFileSync("git", args, { cwd: root });
  git("init", "--quiet");
  git("config", "user.name", "ci");
  git("config", "user.email", "ci@users.noreply.github.com");
  git("config", "core.quotePath", "true");
  const name = "café notes.md";
  const opts = { blocklist: ["private-fixture"] };
  writeFileSync(join(root, name), "private-fixture");
  assert.equal(scanWorkingTree(root, opts).hits.length, 1);
  git("add", "--", name);
  writeFileSync(join(root, name), "clean");
  assert.equal(scanWorkingTree(root, opts).hits.length, 0);
  assert.ok(scanStaged(root, opts).hits.some(hit => hit.includes("matched local blocklist")));
});
