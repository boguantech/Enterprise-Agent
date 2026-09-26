import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = path.resolve(import.meta.dirname, "..");
const repoRoot = path.resolve(root, "..");

const read = (relativePath) => fs.readFileSync(path.join(repoRoot, relativePath), "utf8");

const ROUTE_ACCESS = "frontend/src/lib/route-access.ts";
const LAYOUT = "frontend/src/app/(dashboard)/layout.tsx";
const ADMIN_USERS = "frontend/src/app/(dashboard)/admin/users/page.tsx";
const SETTINGS = "frontend/src/app/(dashboard)/settings/page.tsx";
const LOGIN = "frontend/src/app/(auth)/login/page.tsx";
const REFUSAL = "frontend/src/components/route-access-refusal.tsx";
const CONTENT_REFUSAL = "frontend/src/components/content-domain-refusal.tsx";

test("the route guard uses the sidebar's own predicates and not the retired column", () => {
  const source = read(ROUTE_ACCESS);

  assert.match(source, /export function guardedAreaForPath/, "one shared path-to-area decision");
  assert.match(source, /pathname === "\/admin" \|\| pathname\.startsWith\("\/admin\/"\)/, "admin covers nested paths");
  assert.match(source, /pathname === "\/dam" \|\| pathname\.startsWith\("\/dam\/"\)/, "dam covers nested paths");
  assert.match(source, /pathname === "\/settings" \|\| pathname\.startsWith\("\/settings\/"\)/, "settings covers nested paths");
  assert.match(source, /pathname === "\/content" \|\| pathname\.startsWith\("\/content\/"\)/, "content covers nested paths");

  const canOpen = source.match(/export function canOpenArea[\s\S]*?\n\}/)?.[0] || "";
  assert.match(canOpen, /me\.content_role === "super_admin" \|\| me\.content_role === "workspace_admin"/, "admin follows the sidebar's isAdmin");
  assert.match(canOpen, /me\.dam_binding_enabled === true/, "dam follows the sidebar's damBindingEnabled");
  assert.match(canOpen, /me\.is_global_admin === true/, "settings follows the sidebar's isGlobalAdmin");
  assert.match(canOpen, /me\.content_access_enabled === true/, "content follows the sidebar's contentEnabled");
  assert.doesNotMatch(canOpen, /\bcontent_enabled\b/, "the retired enablement column must not gate anything");
  assert.doesNotMatch(canOpen, /\bis_admin\b/, "the deprecated is_admin flag must not gate anything");
});

test("the guarded predicates are the same conditions the dashboard layout renders the menus from", () => {
  const layout = read(LAYOUT);

  assert.match(layout, /setContentEnabled\(me\.content_access_enabled === true\)/, "sidebar Content group reads content_access_enabled");
  assert.match(layout, /setDamBindingEnabled\(me\.dam_binding_enabled === true\)/, "sidebar DAM group reads dam_binding_enabled");
  assert.match(layout, /setIsAdmin\(me\.content_role === "super_admin" \|\| me\.content_role === "workspace_admin"\)/, "sidebar 系统管理 reads content_role");
  assert.match(layout, /\{isGlobalAdmin && \(/, "the settings entry is only rendered for a global admin");
});

test("the dashboard layout refuses a guarded URL before its children render", () => {
  const layout = read(LAYOUT);

  assert.match(layout, /const area = guardedAreaForPath\(pathname\)/, "the layout resolves the guarded area");
  assert.match(layout, /if \(area && routeIdentity && !canOpenArea\(area, routeIdentity\)\)/, "the layout applies the shared predicate");
  assert.match(layout, /return <RouteAccessRefusal area=\{area\} me=\{routeIdentity\} \/>;/, "a refused URL renders the refusal instead of children");
  assert.match(layout, /return children;/, "an allowed URL still renders its children");
});

test("the account console gates on role and keeps its own check with a recorded reason", () => {
  const page = read(ADMIN_USERS);

  assert.match(page, /!canOpenArea\("admin", me\)/, "the console must gate on the admin predicate, not on Content access");
  assert.match(page, /<RouteAccessRefusal area="admin" me=\{me\} \/>/, "a wrong-role visit renders the admin refusal");
  assert.match(page, /<ContentDomainRefusal \/>/, "a Workspace without Content access keeps the Content refusal");
  assert.match(page, /SWR hooks above fire on mount/, "the page-level check must record why it cannot move to the shared layer");
});

test("a refused visit is not told to assign a role and is not sent to the public landing page", () => {
  const contentRefusal = read(CONTENT_REFUSAL);
  const refusal = read(REFUSAL);

  assert.doesNotMatch(contentRefusal, /用户角色页面分配/, "Content access being off is not a role-assignment problem");
  assert.match(contentRefusal, /这不是角色分配问题/, "the Content refusal must name the real cause");
  assert.match(refusal, /const reachable = firstOpenableArea\(me\);/, "the refusal resolves an area the account can open");
  assert.match(refusal, /const href = reachable \? AREA_PATH\[reachable\] : "\/";/, "the action leaves the public landing page as the last resort only");
  assert.match(refusal, /前往\$\{AREA_LABEL\[reachable\]\}/, "the action names where it goes");
});

test("settings never opens on a tab the visitor cannot see", () => {
  const page = read(SETTINGS);

  assert.match(page, /const visibleActiveTab: ActiveTab =/, "the rendered tab is derived from the visible list");
  assert.match(page, /!canManageCredentials && \(activeTab === "credentials" \|\| activeTab === "scenes"\) \? "mcp" : activeTab/, "a removed initial tab falls back to the first visible one");
  assert.match(page, /const isActive = visibleActiveTab === tab\.id;/, "tab highlighting follows the derived tab");
  assert.match(page, /visibleActiveTab === "mcp" &&/, "panels render from the derived tab");
  assert.doesNotMatch(page, /useEffect\([\s\S]{0,200}setActiveTab\(/, "the fallback must not be written back in an effect");
});

test("a failed domain-grant read is not rendered as an unsold domain", () => {
  const page = read(ADMIN_USERS);

  assert.doesNotMatch(page, /enabled \?\? false/, "a missing or refused grant must not collapse to false");
  assert.match(page, /const grantState = \(domain: string\): "loading" \| "unknown" \| boolean/, "grant reads expose loading and unknown states");
  assert.match(page, /暂时无法确认/, "an unconfirmed grant reads as unconfirmed");
  assert.match(page, /读取中/, "an in-flight grant read reads as loading");
});

test("login lands each account on an area its own session can open", () => {
  const login = read(LOGIN);

  assert.match(login, /const me = await \(needsSetup/, "the sign-in response carries identity");
  assert.match(login, /router\.push\(landingPathFor\(me\)\)/, "the landing path follows the session, not a fixed route");
  assert.doesNotMatch(login, /router\.push\("\/settings"\)/, "settings is global-admin-only and must not be the fixed landing");

  const source = read(ROUTE_ACCESS);
  assert.match(source, /export function landingPathFor\(me: RouteIdentity\): string/, "the landing rule lives with the guard");
});

test("the login surface renders no English chrome", () => {
  const login = read(LOGIN);

  // Rendered copy only: identifiers such as `setPassword` and `{/* Password */}`
  // comments are not chrome.
  for (const label of ["Email Address", "Password"]) {
    assert.doesNotMatch(login, new RegExp(`>\\s*${label}\\s*<`), `login must not render a ${label} label`);
  }
  for (const button of ["Sign In", "Signing In", "Create Admin Account", "Creating Account..."]) {
    assert.doesNotMatch(login, new RegExp(`"${button.replace(/\./g, "\\.")}"`), `login must not render ${button}`);
  }
  assert.doesNotMatch(login, /Powered by Next\.js/, "the footer must not stay English");
  assert.match(login, /邮箱地址/);
  assert.match(login, /登录/);
});
