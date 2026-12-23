// Discord Plus: sidebar panel. One page: status bar with counters, admins, one card per
// Discord role (buttons it may press and entities it may control), "Test as" and the /ha switch.
// No build step and no external libraries. Data from Discord (role and user names) only
// enters the page through textContent, never through innerHTML.

// Texts come from translations/<language>.json (section "sidebar_panel") via the
// websocket; these few are only used until that answer arrives.
const FALLBACK = { title: "Discord Plus", loading: "Loading…", error: "Error" };

// "Buttons: {n}" + {n: 3} -> "Buttons: 3"
// Rights for input that is no button: shown and chosen like buttons in a role.
const inputButtons = (ids, t) => ids.map((id) => ({
  custom_id: id,
  label: id === "dm" ? t.inputDm : id === "assist" ? t.inputAssist : id === "send_to_ha" ? t.inputContext : `/${id.slice(4)}`,
}));

const fmt = (text, values) => String(text ?? "").replace(/\{(\w+)\}/g, (m, k) => (k in values ? values[k] : m));

// Version this file was loaded as: Home Assistant imports it as discord-plus-panel.js?v=<version>.
const LOADED_VERSION = new URL(import.meta.url).searchParams.get("v");
const RELOADED_KEY = "discord_plus_reloaded";

const MAX_LIST = 200;
const USER_ID = /^\d{17,20}$/;
const ALL = "*";

const STYLE = `
  :host { display: block; min-height: 100%; background: var(--primary-background-color); color: var(--primary-text-color); font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif); }
  .toolbar { display: flex; align-items: center; gap: 8px; height: 56px; padding: 0 16px; background: var(--app-header-background-color, var(--primary-color)); color: var(--app-header-text-color, #fff); font-size: 20px; }
  .content { max-width: 900px; margin: 0 auto; padding: 16px 16px 96px; display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; }
  .card { min-width: 0; background: var(--card-background-color); border-radius: var(--ha-card-border-radius, 12px); border: 1px solid var(--divider-color); padding: 16px; }
  h2 { margin: 0 0 4px; font-size: 18px; font-weight: 500; }
  h3 { margin: 18px 0 2px; font-size: 15px; font-weight: 500; }
  h4 { margin: 12px 0 6px; font-size: 13px; font-weight: 500; color: var(--secondary-text-color); }
  p, .help { color: var(--secondary-text-color); margin: 4px 0 8px; font-size: 14px; line-height: 1.4; }
  .intro { margin: 0; font-size: 15px; }
  input[type=text], select { box-sizing: border-box; width: 100%; padding: 8px 10px; font: inherit; color: var(--primary-text-color); background: var(--input-fill-color, var(--secondary-background-color)); border: 1px solid var(--divider-color); border-radius: 6px; }
  button { font: inherit; border: none; border-radius: 6px; padding: 8px 14px; cursor: pointer; background: var(--primary-color); color: var(--text-primary-color, #fff); }
  button.text { background: transparent; color: var(--primary-color); padding: 6px 8px; }
  button.danger { background: transparent; color: var(--error-color, #db4437); padding: 6px 8px; }
  button:disabled { opacity: .5; cursor: default; }
  input[type=checkbox] { width: 18px; height: 18px; margin: 0; cursor: pointer; flex: none; }
  input[type=checkbox]:disabled { cursor: default; }
  .row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  .row input[type=text] { flex: 1 1 220px; width: auto; }
  .warn { display: block; font-size: 13px; color: var(--warning-color, #f57c00); margin: 4px 0; }
  .err { color: var(--error-color, #db4437); }
  .people { display: flex; flex-direction: column; gap: 6px; margin: 10px 0; }
  .person { display: flex; align-items: center; gap: 10px; padding: 6px 6px 6px 10px; border: 1px solid var(--divider-color); border-radius: 8px; }
  .person .who { flex: 1 1 auto; min-width: 0; }
  .person .name { font-weight: 500; }
  .person select { width: auto; max-width: 40%; }
  .person.link { flex-direction: column; align-items: stretch; }
  .linkhead { display: flex; align-items: center; gap: 10px; }
  .linkhead .who { flex: 1 1 auto; min-width: 0; }
  .linkrules { margin: 0 0 4px; }
  .linkrules .row input[type=time] { width: auto; }
  .requests { margin: 10px 0; }
  @media (max-width: 600px) { .linkhead { flex-wrap: wrap; } .linkhead .who { flex-basis: 100%; } }
  .person .name.unknown { font-weight: normal; color: var(--warning-color, #f57c00); }
  .mono { display: block; font-family: monospace; font-size: 12px; color: var(--secondary-text-color); overflow-wrap: anywhere; }
  .seg { display: inline-flex; border: 1px solid var(--divider-color); border-radius: 8px; overflow: hidden; }
  .seg button { background: transparent; color: var(--primary-text-color); border-radius: 0; padding: 6px 12px; }
  .seg button.on { background: color-mix(in srgb, var(--primary-color) 20%, transparent); }
  .split { display: grid; grid-template-columns: 250px minmax(0, 1fr); gap: 12px; margin: 10px 0; }
  @media (max-width: 760px) { .split { grid-template-columns: minmax(0, 1fr); } }
  .rolelist { display: flex; flex-direction: column; gap: 2px; border: 1px solid var(--divider-color); border-radius: 10px; padding: 6px; align-self: start; }
  .roleitem { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; padding: 8px; border-radius: 8px; cursor: pointer; }
  .roleitem:hover { background: var(--secondary-background-color); }
  .roleitem.sel { background: color-mix(in srgb, var(--primary-color) 16%, transparent); }
  .roleitem .name { flex: 1 1 100px; min-width: 0; font-weight: 500; overflow-wrap: anywhere; }
  .roleitem .badges { width: 100%; justify-content: flex-start; padding-left: 20px; }
  .guild { display: block; font-size: 12px; font-weight: normal; color: var(--secondary-text-color); }
  .detail { border: 1px solid var(--divider-color); border-radius: 10px; padding: 14px 16px; min-width: 0; }
  .detailhead { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 10px; }
  .detailhead .name { font-size: 18px; font-weight: 500; flex: 1 1 160px; min-width: 0; overflow-wrap: anywhere; }
  .mwrap { overflow-x: auto; margin-top: 8px; border: 1px solid var(--divider-color); border-radius: 8px; }
  table.matrix { border-collapse: collapse; width: 100%; font-size: 14px; }
  .matrix th, .matrix td { padding: 6px 8px; border-bottom: 1px solid var(--divider-color); text-align: left; vertical-align: middle; }
  .matrix th.rcol { cursor: pointer; white-space: nowrap; font-weight: 500; text-align: center; }
  .matrix th.rcol:hover { background: var(--secondary-background-color); }
  .matrix td.c { text-align: center; white-space: nowrap; }
  .matrix td.c .why { display: block; font-size: 11px; color: var(--secondary-text-color); }
  .matrix td.ent, .matrix th:first-child { position: sticky; left: 0; z-index: 1; background: var(--card-background-color); min-width: 140px; max-width: 220px; overflow-wrap: anywhere; }
  .matrix tr.group td { background: var(--secondary-background-color); font-size: 13px; font-weight: 500; color: var(--secondary-text-color); }
  .sensname { color: var(--warning-color, #f57c00); }
  .avatar { display: inline-flex; align-items: center; justify-content: center; width: 20px; height: 20px; margin: 0 -4px; border-radius: 50%; flex: none; font-size: 11px; font-weight: 500; background: color-mix(in srgb, var(--primary-color) 24%, transparent); color: var(--primary-text-color); }
  .dot { display: inline-block; width: 12px; height: 12px; border-radius: 50%; flex: none; }
  .badges { display: flex; gap: 6px; flex-wrap: wrap; justify-content: flex-end; }
  .badge { font-size: 12px; padding: 2px 8px; border-radius: 10px; background: var(--secondary-background-color); color: var(--secondary-text-color); white-space: nowrap; }
  .badge.on { background: color-mix(in srgb, var(--primary-color) 18%, transparent); color: var(--primary-text-color); }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .chip { display: inline-flex; align-items: center; gap: 6px; padding: 5px 12px 5px 8px; border: 1px solid var(--divider-color); border-radius: 16px; font-size: 14px; cursor: pointer; }
  .chip.checked { border-color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 12%, transparent); }
  .chip.sens { border-style: dashed; }
  .chip.locked { opacity: .7; cursor: default; }
  .check { display: flex; align-items: flex-start; gap: 10px; margin: 8px 0; font-size: 14px; cursor: pointer; }
  .check .help { display: block; margin: 2px 0 0; }
  .list { max-height: 300px; overflow-y: auto; border: 1px solid var(--divider-color); border-radius: 6px; margin-top: 6px; }
  .item { display: flex; align-items: center; gap: 8px; padding: 6px 8px; border-bottom: 1px solid var(--divider-color); font-size: 14px; cursor: pointer; }
  .item:last-child { border-bottom: none; }
  .item .main { flex: 1 1 auto; min-width: 0; }
  .item .why { font-size: 12px; color: var(--secondary-text-color); white-space: nowrap; }
  details { margin-top: 12px; }
  summary { cursor: pointer; font-size: 14px; color: var(--secondary-text-color); }
  details[open] summary { margin-bottom: 6px; }
  .hint { font-size: 13px; color: var(--secondary-text-color); background: var(--secondary-background-color); border-radius: 6px; padding: 8px 10px; margin-top: 12px; }
  .savebar { position: fixed; left: 0; right: 0; bottom: 0; display: flex; justify-content: center; pointer-events: none; padding: 12px; }
  .savebar > div { pointer-events: auto; display: flex; align-items: center; gap: 12px; flex-wrap: wrap; max-width: 868px; width: 100%; padding: 10px 16px; border-radius: 12px; background: var(--card-background-color); border: 1px solid var(--divider-color); box-shadow: 0 4px 16px rgba(0,0,0,.3); }
  .savebar .status { flex: 1 1 auto; font-size: 14px; }
  .hidden { display: none; }
  .pills { display: flex; flex-wrap: wrap; gap: 8px; }
  .pill { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; padding: 4px 10px; border-radius: 14px; background: var(--secondary-background-color); color: var(--secondary-text-color); }
  .pill::before { content: ""; width: 8px; height: 8px; border-radius: 50%; background: currentColor; }
  .pill.ok { color: var(--success-color, #43a047); background: color-mix(in srgb, var(--success-color, #43a047) 14%, transparent); }
  .pill.warn { color: var(--warning-color, #f57c00); background: color-mix(in srgb, var(--warning-color, #f57c00) 14%, transparent); }
  .pill.bad { color: var(--error-color, #db4437); background: color-mix(in srgb, var(--error-color, #db4437) 14%, transparent); }
  .tabs { display: flex; gap: 4px; flex-wrap: wrap; border-bottom: 1px solid var(--divider-color); }
  .tabs button { background: transparent; color: var(--secondary-text-color); border-radius: 6px 6px 0 0; padding: 8px 14px; border-bottom: 2px solid transparent; }
  .tabs button.on { color: var(--primary-text-color); border-bottom-color: var(--primary-color); }
  .limits { display: grid; gap: 8px; margin-top: 8px; }
  .limits .row > span { min-width: 90px; font-size: 14px; color: var(--secondary-text-color); }
  .limits input[type=time], .limits input[type=datetime-local] { width: auto; padding: 6px 8px; font: inherit; color: var(--primary-text-color); background: var(--input-fill-color, var(--secondary-background-color)); border: 1px solid var(--divider-color); border-radius: 6px; }
  .bulk { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; padding: 8px; margin-top: 8px; border-radius: 8px; background: color-mix(in srgb, var(--primary-color) 10%, transparent); }
  .bulk select { width: auto; }
  table.log { border-collapse: collapse; width: 100%; font-size: 13px; }
  .log td { padding: 5px 6px; border-bottom: 1px solid var(--divider-color); vertical-align: top; overflow-wrap: anywhere; }
  .log td.when { white-space: nowrap; color: var(--secondary-text-color); }
  .log tr.denied td { color: var(--error-color, #db4437); }
  .checks { display: grid; gap: 6px; margin-top: 8px; }
  textarea { box-sizing: border-box; width: 100%; min-height: 80px; padding: 8px 10px; font: inherit; color: var(--primary-text-color); background: var(--input-fill-color, var(--secondary-background-color)); border: 1px solid var(--divider-color); border-radius: 6px; }
  pre.yaml { margin: 8px 0; padding: 10px; border-radius: 6px; background: var(--secondary-background-color); font-size: 12px; overflow-x: auto; white-space: pre; }
  .tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 12px; }
  .tile { background: var(--card-background-color); border: 1px solid var(--divider-color); border-radius: var(--ha-card-border-radius, 12px); padding: 12px 16px; }
  .tile .label { font-size: 13px; color: var(--secondary-text-color); }
  .tile .num { font-size: 26px; font-weight: 500; line-height: 1.3; }
  .badge.sens { background: color-mix(in srgb, var(--warning-color, #f57c00) 16%, transparent); color: var(--warning-color, #f57c00); }
  .quick { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 14px; }
  .quick .label { font-size: 13px; color: var(--secondary-text-color); margin-right: 4px; }
  .quick button { background: var(--secondary-background-color); color: var(--primary-text-color); border-radius: 16px; padding: 5px 12px; font-size: 14px; }
  .quick button:hover { background: color-mix(in srgb, var(--primary-color) 16%, transparent); }
  .result { margin-top: 12px; border-top: 1px solid var(--divider-color); padding-top: 8px; }
  .result ul { margin: 4px 0 8px; padding-left: 20px; font-size: 14px; }
  .result li { margin: 2px 0; }
`;

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "class") node.className = value;
    else if (key === "text") node.textContent = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (value !== undefined && value !== null && value !== false) node[key] = value;
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

function limitExpired(limit) {
  return Boolean(limit && limit.until && new Date(limit.until) <= new Date());
}

// Local "YYYY-MM-DDTHH:MM" for <input type=datetime-local> and back to an ISO time with offset.
function toLocalInput(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function fromLocalInput(value) {
  if (!value) return "";
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? "" : d.toISOString();
}

// Very small YAML writer for the message builder (strings quoted as JSON, which YAML accepts).
function toYaml(value, indent = "") {
  if (Array.isArray(value)) {
    return value.map((v) => {
      if (v && typeof v === "object") {
        const inner = toYaml(v, `${indent}  `).replace(/^\s+/, "");
        return `${indent}- ${inner}`;
      }
      return `${indent}- ${JSON.stringify(v)}`;
    }).join("\n");
  }
  return Object.entries(value).map(([k, v]) => {
    if (v && typeof v === "object") return `${indent}${k}:\n${toYaml(v, `${indent}  `)}`;
    return `${indent}${k}: ${typeof v === "string" ? JSON.stringify(v) : v}`;
  }).join("\n");
}

function patternMatches(pattern, value) {
  // Same as fnmatchcase in the backend for * and ?.
  const re = pattern.replace(/[.+^${}()|[\]\\]/g, "\\$&").replace(/\*/g, ".*").replace(/\?/g, ".");
  return new RegExp(`^${re}$`).test(value);
}

const splitList = (text) => text.split(/[,;\n]/).map((s) => s.trim()).filter(Boolean);
const roleColor = (info) => (info && info.color ? `#${info.color.toString(16).padStart(6, "0")}` : "var(--secondary-text-color)");

function entityReason(rule, entity, sensitive) {
  // Same as may_control in the backend, without the admin rule.
  if (rule.entities.includes(entity.entity_id)) return "explicit";
  if (sensitive.has(entity.domain) && !rule.sensitive) return null;
  if (entity.area && rule.areas.includes(entity.area)) return "area";
  if (rule.domains.includes(entity.domain)) return "domain";
  if (entity.labels.some((l) => rule.labels.includes(l))) return "label";
  return null;
}

// Quick-start templates for a role: domains to add (only those Discord Plus supports) or all buttons.
const TEMPLATES = [
  { key: "tplLights", domains: ["light", "scene"] },
  { key: "tplMedia", domains: ["media_player"] },
  { key: "tplSafe", safe: true },
  { key: "tplButtons", buttons: true },
];

class DiscordPlusPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._loaded = false;
    this._data = null;
    this._dirty = false;
    this._selected = null;
    try { this._view = localStorage.getItem("discord_plus_view") || "roles"; } catch (e) { this._view = "roles"; }
    this._filters = {};
    try { this._tab = localStorage.getItem("discord_plus_tab") || "rights"; } catch (e) { this._tab = "rights"; }
    this._bulk = new Set();
    this._roleQuery = "";
  }

  set hass(hass) {
    this._hass = hass;
    if (this._menu) this._menu.hass = hass;
    if (!this._loaded) {
      this._loaded = true;
      this._t = { ...FALLBACK };
      this._load();
    }
  }

  set narrow(narrow) {
    this._narrow = narrow;
    if (this._menu) this._menu.narrow = narrow;
  }

  async _load() {
    this._render();
    try {
      const data = await this._hass.callWS({ type: "discord_plus/get_permissions", language: this._hass.language });
      if (this._reloadForUpdate(data.version)) return;
      this._t = { ...FALLBACK, ...(data.texts || {}) };
      this._data = {
        admins: [...data.admins],
        names: { ...(data.admin_names || {}) },
        rules: JSON.parse(JSON.stringify(data.rules || {})),
        // Rights that are no button (DMs, Assist, message menu, own commands) are chosen like buttons.
        buttons: [...inputButtons(data.inputs || [], this._t), ...(data.buttons || [])],
        roles: data.roles || [],
        rolesError: data.roles_error,
        entityRules: JSON.parse(JSON.stringify(data.entity_rules || {})),
        slash: Boolean(data.slash_command),
        assist: Boolean(data.assist),
        entities: data.entities || [],
        areas: data.areas || [],
        labels: data.labels || [],
        domains: data.domains || [],
        sensitive: new Set(data.sensitive_domains || []),
        status: data.status || {},
        people: JSON.parse(JSON.stringify(data.people || {})),
        persons: data.persons || [],
        zones: data.zones || [],
        phones: data.phones || [],
        requests: data.link_requests || [],
        limits: JSON.parse(JSON.stringify(data.limits || {})),
        channels: data.channels || [],
        security: data.security || {},
        activity: data.activity || [],
      };
      this._test = null;
      this._dirty = false;
      this._status = "";
      this._statusErr = false;
    } catch (err) {
      this._status = `${this._t.error}: ${err.message || err.code || err}`;
      this._statusErr = true;
    }
    this._render();
  }

  // After an update an open tab still runs the old panel code: the new file cannot replace a
  // custom element that is already defined. Reload the page once so the new version loads.
  // Still old after that (browser cache)? Then the status bar asks for Ctrl+Shift+R.
  _reloadForUpdate(version) {
    this._stale = false;
    if (!LOADED_VERSION || !version || LOADED_VERSION === version) return false;
    try {
      if (sessionStorage.getItem(RELOADED_KEY) !== version) {
        sessionStorage.setItem(RELOADED_KEY, version);
        location.reload();
        return true;
      }
    } catch (e) { /* no sessionStorage: do not risk a reload loop */ }
    this._stale = true;
    return false;
  }

  _markDirty() {
    this._renderStatus();
    if (this._test && this._rerunTest) {
      clearTimeout(this._testTimer);
      this._testTimer = setTimeout(() => this._rerunTest(), 400);
    }
    this._dirty = true;
    this._status = this._t.unsaved;
    this._statusErr = false;
    this._renderSavebar();
  }

  async _save() {
    this._saveBtn.disabled = true;
    try {
      const result = await this._hass.callWS({
        type: "discord_plus/save_permissions",
        admins: this._data.admins,
        rules: this._data.rules,
        entity_rules: this._data.entityRules,
        slash_command: this._data.slash,
        assist: this._data.assist,
        people: this._data.people,
        limits: this._data.limits,
      });
      const before = this._roleIds().map((id) => [id, (this._data.rules[id] || this._data.entityRules[id]).name, this._isUser(id)]);
      this._data.rules = result.rules;
      this._data.entityRules = result.entity_rules;
      this._data.slash = result.slash_command;
      this._data.assist = Boolean(result.assist);
      this._data.people = result.people || {};
      this._data.limits = result.limits || {};
      // The backend drops roles that may do nothing; keep showing them until the page reloads.
      for (const [id, name, user] of before) this._ensureRule(id, name, user);
      this._dirty = false;
      this._status = this._t.saved;
      this._statusErr = false;
      this._render();
      clearTimeout(this._savedTimer);
      this._savedTimer = setTimeout(() => {
        if (!this._dirty) { this._status = ""; this._renderSavebar(); }
      }, 4000);
    } catch (err) {
      this._status = `${this._t.error}: ${err.code === "invalid" && this._t.needAdmin ? this._t.needAdmin : err.message || err.code || err}`;
      this._statusErr = true;
      this._renderSavebar();
    } finally {
      if (this._saveBtn) this._saveBtn.disabled = false;
    }
  }

  _roleInfo(roleId) {
    return this._data.roles.find((r) => r.id === roleId);
  }

  _domainName(domain) {
    const name = this._hass && this._hass.localize ? this._hass.localize(`component.${domain}.title`) : "";
    return name || domain;
  }

  // ---------- page ----------

  _render() {
    const t = this._t;
    const root = this.shadowRoot;
    root.replaceChildren();
    root.append(el("style", { text: STYLE }));

    this._menu = document.createElement("ha-menu-button");
    this._menu.hass = this._hass;
    this._menu.narrow = this._narrow;
    root.append(el("div", { class: "toolbar" }, this._menu, el("span", { text: t.title })));

    const content = el("div", { class: "content" });
    root.append(content);

    if (!this._data) {
      content.append(el("div", { class: "card" },
        el("p", { class: this._statusErr ? "err" : "", text: this._status || t.loading })));
      return;
    }

    this._statusEl0 = el("div", { style: "display:grid;gap:12px" });
    content.append(this._statusEl0);
    this._renderStatus();
    content.append(this._tabs());
    if (this._tab === "links") content.append(this._peopleCard());
    else if (this._tab === "activity") content.append(this._securityCard(), this._activityCard());
    else if (this._tab === "tools") content.append(this._builderCard(), this._backupCard());
    else {
      content.append(el("p", { class: "intro", text: t.intro }));
      content.append(this._adminsCard());
      content.append(this._rolesSection());
      content.append(this._testCard());
      content.append(this._slashCard());
    }

    this._saveBtn = el("button", { text: t.save, onclick: () => this._save() });
    this._discardBtn = el("button", { class: "text", text: t.discard, onclick: () => this._load() });
    this._statusEl = el("span", { class: "status" });
    this._savebar = el("div", { class: "savebar" }, el("div", {}, this._statusEl, this._discardBtn, this._saveBtn));
    root.append(this._savebar);
    this._renderSavebar();
  }

  _renderSavebar() {
    if (!this._savebar) return;
    const visible = this._dirty || this._status;
    this._savebar.classList.toggle("hidden", !visible);
    this._statusEl.textContent = this._status || "";
    this._statusEl.className = this._statusErr ? "status err" : "status";
    this._saveBtn.classList.toggle("hidden", !this._dirty);
    this._discardBtn.classList.toggle("hidden", !this._dirty);
  }

  // ---------- status bar ----------

  _sensitiveCount(erule) {
    const d = this._data;
    return d.entities.filter((e) => d.sensitive.has(e.domain) && entityReason(erule, e, d.sensitive)).length;
  }

  _renderStatus() {
    if (!this._statusEl0 || !this._data) return;
    const t = this._t;
    const d = this._data;
    const st = d.status;
    const ids = this._roleIds();
    const reach = new Set();
    let sensitiveRoles = 0;
    for (const id of ids) {
      const erule = d.entityRules[id];
      if (!erule) continue;
      for (const e of d.entities) if (entityReason(erule, e, d.sensitive)) reach.add(e.entity_id);
      if (this._sensitiveCount(erule)) sensitiveRoles += 1;
    }
    const pill = (kind, text) => el("span", { class: `pill ${kind}`, text });
    const pills = [
      this._stale ? pill("warn", t.newVersion) : null,
      st.connected ? pill("ok", fmt(t.statusConnected, { bot: st.bot_name || "?" })) : pill("bad", t.statusOffline),
      st.bot_public === true ? pill("warn", t.statusPublic) : st.bot_public === false ? pill("ok", t.statusPrivate) : null,
      pill(d.slash ? "ok" : "", d.slash ? t.statusSlashOn : t.statusSlashOff),
      sensitiveRoles ? pill("warn", fmt(t.statusSensitive, { n: sensitiveRoles })) : null,
    ];
    const tile = (label, n) => el("div", { class: "tile" }, el("div", { class: "label", text: label }), el("div", { class: "num", text: String(n) }));
    this._statusEl0.replaceChildren(
      el("div", { class: "pills" }, pills),
      el("div", { class: "tiles" },
        tile(t.admins, d.admins.length),
        tile(t.roles, ids.filter((id) => !this._isUser(id)).length),
        tile(t.tileUsers, ids.filter((id) => this._isUser(id)).length),
        tile(t.tileButtons, d.buttons.length),
        tile(t.tileEntities, reach.size)),
    );
  }

  // ---------- admins ----------

  _adminsCard() {
    const t = this._t;
    const d = this._data;
    const people = el("div", { class: "people" }, d.admins.map((id) => {
      const name = d.names[id];
      return el("div", { class: "person" },
        el("span", { class: "who" },
          el("span", { class: name ? "name" : "name unknown", text: name || (id in d.names ? t.adminUnknown : "…") }),
          el("span", { class: "mono", text: id }),
        ),
        el("button", {
          class: "danger", text: t.removeAdmin, disabled: d.admins.length < 2,
          onclick: () => { d.admins = d.admins.filter((a) => a !== id); this._markDirty(); this._render(); },
        }),
      );
    }));

    const error = el("div", { class: "warn hidden" });
    const input = el("input", { type: "text", inputMode: "numeric", placeholder: t.adminPlaceholder });
    const add = async () => {
      const id = input.value.trim();
      if (!USER_ID.test(id)) {
        error.textContent = t.adminInvalid;
        error.classList.remove("hidden");
        return;
      }
      if (!d.admins.includes(id)) {
        d.admins.push(id);
        this._markDirty();
      }
      this._render();
      try {
        Object.assign(d.names, await this._hass.callWS({ type: "discord_plus/user_names", ids: [id] }));
      } catch (err) {
        d.names[id] = null;
      }
      this._render();
    };
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") add(); });

    return el("div", { class: "card" },
      el("h2", { text: t.admins }),
      el("div", { class: "help", text: t.adminsHelp }),
      people,
      el("div", { class: "row" }, input, el("button", { text: t.adminAdd, onclick: add })),
      error,
      el("div", { class: "help", text: t.adminIdHelp }),
    );
  }

  // ---------- roles ----------

  // Roles first, then Discord users with their own rules.
  _roleIds() {
    const d = this._data;
    const ids = [...new Set([...Object.keys(d.rules), ...Object.keys(d.entityRules)])];
    return [...ids.filter((id) => !this._isUser(id)), ...ids.filter((id) => this._isUser(id))];
  }

  _isUser(id) {
    const d = this._data;
    return Boolean((d.rules[id] && d.rules[id].user) || (d.entityRules[id] && d.entityRules[id].user));
  }

  // Colour dot for a role, initial for a user.
  _marker(id) {
    if (!this._isUser(id)) return el("span", { class: "dot", style: `background:${roleColor(this._roleInfo(id))}` });
    return el("span", { class: "avatar", text: (this._roleName(id) || "?").trim().charAt(0).toUpperCase() });
  }

  _ensureRule(roleId, name, user = false) {
    const d = this._data;
    user = user || this._isUser(roleId);
    d.rules[roleId] = d.rules[roleId] || { name, allow: [] };
    const e = d.entityRules[roleId] = d.entityRules[roleId] || { name, sensitive: false };
    if (user) { d.rules[roleId].user = true; e.user = true; }
    for (const key of ["entities", "areas", "domains", "labels"]) e[key] = e[key] || [];
    return [d.rules[roleId], e];
  }

  _rule(roleId) {
    const d = this._data;
    return this._ensureRule(roleId, (d.rules[roleId] || d.entityRules[roleId]).name);
  }

  _roleName(roleId) {
    const [rule, erule] = this._rule(roleId);
    if (roleId.startsWith("person.")) {
      const person = this._data.persons.find((p) => p.entity_id === roleId);
      if (person) { rule.name = person.name; erule.name = person.name; }
      return rule.name;
    }
    if (this._isUser(roleId)) {
      const name = this._data.names[roleId];
      if (name) { rule.name = name; erule.name = name; } // follow name changes in Discord
      return rule.name;
    }
    const info = this._roleInfo(roleId);
    if (info) { rule.name = info.name; erule.name = info.name; } // follow renames in Discord
    return info ? info.name : rule.name;
  }

  _rolesSection() {
    const t = this._t;
    const d = this._data;
    const view = this._view === "matrix" ? "matrix" : "roles";
    const setView = (v) => {
      this._view = v;
      try { localStorage.setItem("discord_plus_view", v); } catch (e) { /* private mode */ }
      this._render();
    };
    const section = el("div", { class: "card" },
      el("div", { class: "row", style: "justify-content:space-between" },
        el("h2", { text: t.rolesAndUsers }),
        el("div", { class: "seg" },
          el("button", { class: view === "roles" ? "on" : "", text: t.viewRoles, onclick: () => setView("roles") }),
          el("button", { class: view === "matrix" ? "on" : "", text: t.viewMatrix, onclick: () => setView("matrix") }))),
      el("div", { class: "help", text: view === "matrix" ? t.matrixHelp : t.rolesHelp }));
    if (d.rolesError) section.append(el("div", { class: "warn", text: `${t.rolesError}: ${d.rolesError}` }));
    const ids = this._roleIds();
    this._badgeEls = {};
    if (!ids.length) section.append(el("p", { text: t.noRules }));
    else if (view === "matrix") section.append(this._matrix(ids));
    else {
      const q = this._roleQuery.toLowerCase();
      const shown = ids.filter((id) => !q || this._roleName(id).toLowerCase().includes(q) || id.includes(q));
      if (!shown.includes(this._selected)) this._selected = shown[0] || ids[0];
      const search = el("input", {
        type: "text", placeholder: t.roleSearch, value: this._roleQuery,
        oninput: (e) => {
          this._roleQuery = e.target.value;
          const pos = e.target.selectionStart;
          this._render();
          const again = this.shadowRoot.querySelector("input.rolesearch");
          if (again) { again.focus(); again.setSelectionRange(pos, pos); }
        },
      });
      search.classList.add("rolesearch");
      section.append(el("div", { class: "row", style: "margin-top:8px" }, search));
      if (this._bulk.size) section.append(this._bulkBar(ids));
      section.append(el("div", { class: "split" },
        el("div", { class: "rolelist" }, shown.map((id) => this._roleItem(id))),
        this._roleDetail(this._selected)));
    }

    const taken = new Set(ids);
    const available = d.roles.filter((r) => !taken.has(r.id));
    const multiGuild = new Set(d.roles.map((r) => r.guild)).size > 1;
    if (available.length) {
      const select = el("select", {
        onchange: () => {
          const role = this._roleInfo(select.value);
          if (!role) return;
          this._ensureRule(role.id, role.name);
          this._selected = role.id;
          this._view = "roles";
          this._markDirty();
          this._render();
        },
      },
      el("option", { value: "", text: t.addRole }),
      available.map((r) => el("option", { value: r.id, text: multiGuild ? `${r.name} (${r.guild})` : r.name })));
      section.append(select);
    }
    section.append(this._addUserRow());
    return section;
  }

  // A single Discord user with their own rights, next to the roles.
  _addUserRow() {
    const t = this._t;
    const d = this._data;
    const error = el("div", { class: "warn hidden" });
    const input = el("input", { type: "text", inputMode: "numeric", placeholder: t.adminPlaceholder });
    const add = async () => {
      const id = input.value.trim();
      if (!USER_ID.test(id)) {
        error.textContent = t.adminInvalid;
        error.classList.remove("hidden");
        return;
      }
      if (!d.rules[id] && !d.entityRules[id]) {
        this._ensureRule(id, id, true);
        this._markDirty();
      }
      this._selected = id;
      this._view = "roles";
      this._render();
      try {
        Object.assign(d.names, await this._hass.callWS({ type: "discord_plus/user_names", ids: [id] }));
      } catch (err) {
        d.names[id] = null;
      }
      this._render();
    };
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") add(); });
    return el("div", { style: "margin-top:8px" },
      el("div", { class: "row" }, input, el("button", { text: t.addUser, onclick: add })),
      error,
      d.persons.length ? this._addPersonRow() : null);
  }

  // Rights for an HA person: they count for every Discord user linked to that person.
  _addPersonRow() {
    const t = this._t;
    const d = this._data;
    let chosen = "";
    const add = () => {
      const person = d.persons.find((p) => p.entity_id === chosen);
      if (!person) return;
      if (!d.rules[chosen] && !d.entityRules[chosen]) {
        this._ensureRule(chosen, person.name, true);
        this._markDirty();
      }
      this._selected = chosen;
      this._view = "roles";
      this._render();
    };
    return el("div", { class: "row", style: "margin-top:8px" },
      this._personSelect("", (e) => { chosen = e.target.value; }),
      el("button", { text: t.addPerson, onclick: add }));
  }

  // Badges with what a role may do; every copy on the page is refreshed by _fillBadges.
  _badges(roleId) {
    const box = el("span", { class: "badges" });
    (this._badgeEls[roleId] = this._badgeEls[roleId] || []).push(box);
    this._fillBadges(roleId);
    return box;
  }

  _fillBadges(roleId) {
    const t = this._t;
    const d = this._data;
    const [rule, erule] = this._rule(roleId);
    const all = rule.allow.includes(ALL);
    const nButtons = all ? t.all : d.buttons.filter((b) => rule.allow.some((p) => patternMatches(p, b.custom_id))).length;
    const nEntities = d.entities.filter((e) => entityReason(erule, e, d.sensitive)).length;
    const nothing = !all && !rule.allow.length && !nEntities;
    for (const box of this._badgeEls[roleId] || []) {
      box.replaceChildren(...(nothing
        ? [el("span", { class: "badge", text: t.nothingYet })]
        : [
          el("span", { class: nButtons ? "badge on" : "badge", text: fmt(t.countButtons, { n: nButtons }) }),
          el("span", { class: nEntities ? "badge on" : "badge", text: fmt(t.countEntities, { n: nEntities }) }),
          this._sensitiveCount(erule) ? el("span", { class: "badge sens", text: t.badgeSensitive }) : null,
          d.limits[roleId] ? el("span", { class: "badge", text: limitExpired(d.limits[roleId]) ? t.badgeExpired : t.badgeLimited }) : null,
        ].filter(Boolean)));
    }
  }

  _guildLine(roleId) {
    const t = this._t;
    const d = this._data;
    if (roleId.startsWith("person.")) {
      const n = Object.values(d.people).filter((l) => l.person === roleId).length;
      return el("span", { class: n ? "guild" : "guild warn", text: `${fmt(t.personRule, { n })} · ${roleId}` });
    }
    if (this._isUser(roleId)) {
      const unknown = d.names[roleId] === null;
      return el("span", { class: unknown ? "guild warn" : "guild", text: `${unknown ? t.adminUnknown : t.discordUser} · ${roleId}` });
    }
    const info = this._roleInfo(roleId);
    if (!info) return d.roles.length ? el("span", { class: "warn", text: t.notFound }) : null;
    return new Set(d.roles.map((r) => r.guild)).size > 1 ? el("span", { class: "guild", text: info.guild }) : null;
  }

  _roleItem(roleId) {
    return el("div", {
      class: roleId === this._selected ? "roleitem sel" : "roleitem",
      onclick: () => { this._selected = roleId; this._render(); },
    },
    el("input", {
      type: "checkbox", checked: this._bulk.has(roleId), title: this._t.bulkSelect,
      onclick: (e) => e.stopPropagation(),
      onchange: (e) => { if (e.target.checked) this._bulk.add(roleId); else this._bulk.delete(roleId); this._render(); },
    }),
    this._marker(roleId),
    el("span", { class: "name" }, this._roleName(roleId), this._guildLine(roleId)),
    this._badges(roleId));
  }

  _roleDetail(roleId) {
    const t = this._t;
    const d = this._data;
    const [rule, erule] = this._rule(roleId);
    const changed = () => { this._markDirty(); this._fillBadges(roleId); };
    const quick = el("div", { class: "quick" },
      el("span", { class: "label", text: t.quickStart }),
      TEMPLATES.map((tpl) => el("button", {
        text: `+ ${t[tpl.key]}`,
        onclick: () => {
          if (tpl.buttons) {
            if (!rule.allow.includes(ALL)) rule.allow.push(ALL);
          } else {
            const add = tpl.safe ? d.domains.filter((dom) => !d.sensitive.has(dom)) : tpl.domains.filter((dom) => d.domains.includes(dom));
            for (const dom of add) if (!erule.domains.includes(dom)) erule.domains.push(dom);
          }
          this._markDirty();
          this._render();
        },
      })));
    return el("div", { class: "detail" },
      el("div", { class: "detailhead" },
        this._marker(roleId),
        el("span", { class: "name" }, this._roleName(roleId), this._guildLine(roleId)),
        this._badges(roleId)),
      quick,
      this._copyFrom(roleId),
      this._buttonsPart(rule, changed),
      this._entitiesPart(roleId, erule, changed),
      this._limitsPart(roleId, changed),
      el("div", { class: "row", style: "justify-content:flex-end;margin-top:12px" },
        el("button", {
          class: "danger", text: this._isUser(roleId) ? t.removeUser : t.remove,
          onclick: () => {
            delete d.rules[roleId];
            delete d.entityRules[roleId];
            delete d.limits[roleId];
            this._bulk.delete(roleId);
            this._selected = null;
            this._markDirty();
            this._render();
          },
        })),
    );
  }

  // ---------- table: entities and buttons x roles ----------

  _matrix(ids) {
    const t = this._t;
    const d = this._data;
    const areaName = new Map(d.areas.map((a) => [a.id, a.name]));
    const box = el("div", { class: "mwrap" });
    const filter = el("input", {
      type: "text", placeholder: t.filter, value: this._mFilter || "",
      oninput: (e) => { this._mFilter = e.target.value; draw(); },
    });
    const areaSel = el("select", {
      style: "width:auto;flex:0 1 200px",
      onchange: (e) => { this._mArea = e.target.value; draw(); },
    },
    el("option", { value: "", text: t.allAreas }),
    d.areas.map((a) => el("option", { value: a.id, text: a.name, selected: this._mArea === a.id })));

    const changed = () => { this._markDirty(); draw(); };
    const cell = (checked, why, onchange) => el("td", { class: "c", title: why || "" },
      el("input", { type: "checkbox", checked, disabled: Boolean(why), onchange }),
      why ? el("span", { class: "why", text: why }) : null);
    const group = (text) => el("tr", { class: "group" }, el("td", { colSpan: ids.length + 1, text }));

    const draw = () => {
      const q = (this._mFilter || "").toLowerCase();
      const rows = [];
      if (!this._mArea) {
        const buttons = d.buttons.filter((b) => !q || b.custom_id.toLowerCase().includes(q) || (b.label || "").toLowerCase().includes(q));
        if (buttons.length) rows.push(group(t.sectionButtons));
        for (const b of buttons) {
          rows.push(el("tr", {},
            el("td", { class: "ent" }, b.label || b.custom_id, el("span", { class: "mono", text: b.custom_id })),
            ids.map((id) => {
              const [rule] = this._rule(id);
              const exact = rule.allow.includes(b.custom_id);
              const via = rule.allow.includes(ALL) ? t.all : rule.allow.find((p) => p !== b.custom_id && patternMatches(p, b.custom_id));
              return cell(exact || Boolean(via), exact ? "" : via, (e) => {
                rule.allow = rule.allow.filter((p) => p !== b.custom_id);
                if (e.target.checked) rule.allow.push(b.custom_id);
                changed();
              });
            })));
        }
      }
      const entities = d.entities
        .filter((e) => !this._mArea || e.area === this._mArea)
        .filter((e) => !q || e.entity_id.toLowerCase().includes(q) || (e.name || "").toLowerCase().includes(q))
        .sort((a, b) => {
          const an = a.area ? areaName.get(a.area) || a.area : "\uffff";
          const bn = b.area ? areaName.get(b.area) || b.area : "\uffff";
          return an.localeCompare(bn) || (a.name || a.entity_id).localeCompare(b.name || b.entity_id);
        });
      let lastArea;
      for (const e of entities.slice(0, MAX_LIST)) {
        if (e.area !== lastArea || rows.length === 0) {
          lastArea = e.area;
          rows.push(group(e.area ? areaName.get(e.area) || e.area : t.noArea));
        }
        rows.push(el("tr", {},
          el("td", { class: "ent" },
            el("span", { class: d.sensitive.has(e.domain) ? "sensname" : "", text: e.name || e.entity_id }),
            el("span", { class: "mono", text: e.entity_id })),
          ids.map((id) => {
            const [, erule] = this._rule(id);
            const reason = entityReason(erule, e, d.sensitive);
            const why = reason && reason !== "explicit" ? t[`via${reason[0].toUpperCase()}${reason.slice(1)}`] : "";
            return cell(Boolean(reason), why, (ev) => {
              erule.entities = erule.entities.filter((x) => x !== e.entity_id);
              if (ev.target.checked) erule.entities.push(e.entity_id);
              changed();
            });
          })));
      }
      if (entities.length > MAX_LIST) rows.push(group(fmt(t.more, { n: entities.length - MAX_LIST })));
      const head = el("tr", {}, el("th", {}), ids.map((id) => el("th", {
        class: "rcol", title: this._roleName(id),
        onclick: () => { this._selected = id; this._view = "roles"; this._render(); },
      }, this._marker(id), " ", this._roleName(id))));
      box.replaceChildren(el("table", { class: "matrix" }, head, rows));
    };
    draw();
    return el("div", {}, el("div", { class: "row" }, filter, areaSel), box);
  }

  _buttonsPart(rule, changed) {
    const t = this._t;
    const d = this._data;
    const known = new Set(d.buttons.map((b) => b.custom_id));
    const patterns = () => rule.allow.filter((p) => p !== ALL && !known.has(p));
    const part = el("div", {});
    const draw = () => {
      const all = rule.allow.includes(ALL);
      const chips = d.buttons.map((b) => {
        const exact = rule.allow.includes(b.custom_id);
        const via = rule.allow.find((p) => p !== b.custom_id && patternMatches(p, b.custom_id));
        const checked = exact || Boolean(via);
        const locked = !exact && Boolean(via);
        return el("label", {
          class: `chip${checked ? " checked" : ""}${locked ? " locked" : ""}`,
          title: locked ? `${t.viaPattern}: ${via}` : b.custom_id,
        },
        el("input", {
          type: "checkbox", checked, disabled: locked,
          onchange: (e) => {
            rule.allow = rule.allow.filter((p) => p !== b.custom_id);
            if (e.target.checked) rule.allow.push(b.custom_id);
            changed();
            draw();
          },
        }),
        b.label || b.custom_id);
      });
      part.replaceChildren(
        el("h3", { text: t.sectionButtons }),
        el("div", { class: "help", text: t.sectionButtonsHelp }),
        el("label", { class: "check" },
          el("input", {
            type: "checkbox", checked: all,
            onchange: (e) => {
              rule.allow = rule.allow.filter((p) => p !== ALL);
              if (e.target.checked) rule.allow.push(ALL);
              changed();
              draw();
            },
          }),
          el("span", { text: t.allButtons })),
        d.buttons.length ? el("div", { class: "chips" }, chips) : el("div", { class: "help", text: t.noButtons }),
        el("details", { open: patterns().length > 0 },
          el("summary", { text: t.advanced }),
          el("div", { class: "help", text: t.patternsHelp }),
          el("input", {
            type: "text", value: patterns().join(", "), placeholder: "pb_*",
            onchange: (e) => {
              const keep = rule.allow.filter((p) => p === ALL || known.has(p));
              rule.allow = [...keep, ...splitList(e.target.value).filter((p) => !keep.includes(p))];
              changed();
              draw();
            },
          })),
      );
    };
    draw();
    return part;
  }

  _entitiesPart(roleId, rule, changed) {
    const t = this._t;
    const d = this._data;
    const list = el("div", { class: "list" });
    const update = () => { changed(); this._renderEntityList(list, roleId, changed); };
    const chips = (key, items) => el("div", { class: "chips" }, items.map(([value, label, sens]) => {
      const checked = rule[key].includes(value);
      const chip = el("label", { class: `chip${sens ? " sens" : ""}${checked ? " checked" : ""}`, title: value },
        el("input", {
          type: "checkbox", checked,
          onchange: (e) => {
            rule[key] = rule[key].filter((v) => v !== value);
            if (e.target.checked) rule[key].push(value);
            chip.classList.toggle("checked", e.target.checked);
            update();
          },
        }),
        label);
      return chip;
    }));

    const part = el("div", {},
      el("h3", { text: t.sectionEntities }),
      el("div", { class: "help", text: t.sectionEntitiesHelp }),
      d.areas.length ? el("h4", { text: t.areas }) : null,
      d.areas.length ? chips("areas", d.areas.map((a) => [a.id, a.name])) : null,
      el("h4", { text: t.domains }),
      chips("domains", d.domains.map((dom) => [dom, this._domainName(dom), d.sensitive.has(dom)])),
      d.labels.length ? el("h4", { text: t.labels }) : null,
      d.labels.length ? chips("labels", d.labels.map((l) => [l.id, l.name])) : null,
      el("label", { class: "check" },
        el("input", {
          type: "checkbox", checked: rule.sensitive,
          onchange: (e) => { rule.sensitive = e.target.checked; update(); },
        }),
        el("span", {}, t.sensitive, el("span", { class: "help", text: t.sensitiveHelp }))),
      el("h4", { text: t.entities }),
      el("input", {
        type: "text", placeholder: t.filter, value: this._filters[roleId] || "",
        oninput: (e) => { this._filters[roleId] = e.target.value; this._renderEntityList(list, roleId, changed); },
      }),
      list,
    );
    this._renderEntityList(list, roleId, changed);
    return part;
  }

  _renderEntityList(list, roleId, changed) {
    const t = this._t;
    const d = this._data;
    const rule = d.entityRules[roleId];
    const query = (this._filters[roleId] || "").toLowerCase();
    const areaName = new Map(d.areas.map((a) => [a.id, a.name]));
    const matches = d.entities.filter((e) => !query
      || e.entity_id.toLowerCase().includes(query) || (e.name || "").toLowerCase().includes(query));
    list.replaceChildren(...matches.slice(0, MAX_LIST).map((e) => {
      const reason = entityReason(rule, e, d.sensitive);
      const viaOther = reason && reason !== "explicit";
      return el("label", { class: "item" },
        el("input", {
          type: "checkbox", checked: Boolean(reason), disabled: viaOther,
          onchange: (ev) => {
            rule.entities = rule.entities.filter((x) => x !== e.entity_id);
            if (ev.target.checked) rule.entities.push(e.entity_id);
            changed();
            this._renderEntityList(list, roleId, changed);
          },
        }),
        el("span", { class: "main" }, e.name || e.entity_id, el("span", { class: "mono", text: e.entity_id })),
        el("span", { class: "why", text: viaOther ? t[`via${reason[0].toUpperCase()}${reason.slice(1)}`] : (e.area ? areaName.get(e.area) || e.area : t.noArea) }),
      );
    }));
    if (matches.length > MAX_LIST) list.append(el("div", { class: "item help", text: fmt(t.more, { n: matches.length - MAX_LIST }) }));
  }

  // ---------- test as ----------

  _testCard() {
    const t = this._t;
    const d = this._data;
    const result = el("div", {});
    const error = el("div", { class: "warn hidden" });
    const input = el("input", { type: "text", inputMode: "numeric", placeholder: t.adminPlaceholder, value: (this._test && this._test.id) || "" });
    const button = el("button", { text: t.testButton });
    const run = async () => {
      const id = input.value.trim();
      if (!USER_ID.test(id)) {
        error.textContent = t.adminInvalid;
        error.classList.remove("hidden");
        return;
      }
      error.classList.add("hidden");
      button.disabled = true;
      result.replaceChildren(el("p", { text: t.loading }));
      try {
        const res = await this._hass.callWS({
          type: "discord_plus/test_user", user_id: id, language: this._hass.language,
          admins: d.admins, rules: d.rules, entity_rules: d.entityRules, people: d.people, limits: d.limits,
        });
        this._test = { id, res, sig: this._rulesSig() };
        this._drawTest(result, res);
      } catch (err) {
        result.replaceChildren(el("p", { class: "err", text: `${t.error}: ${err.message || err.code || err}` }));
      } finally {
        button.disabled = false;
      }
    };
    this._rerunTest = run;
    button.addEventListener("click", run);
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") run(); });
    // After a redraw: show the last answer, or test again if the rules changed since.
    if (this._test) {
      if (this._test.sig === this._rulesSig()) this._drawTest(result, this._test.res);
      else { clearTimeout(this._testTimer); this._testTimer = setTimeout(run, 0); }
    }
    return el("div", { class: "card" },
      el("h2", { text: t.testTitle }),
      el("div", { class: "help", text: t.testHelp }),
      el("div", { class: "row" }, input, button),
      error,
      result,
    );
  }

  _rulesSig() {
    const d = this._data;
    return JSON.stringify([d.admins, d.rules, d.entityRules, d.people, d.limits]);
  }

  _drawTest(box, res) {
    const t = this._t;
    const d = this._data;
    const parts = [];
    parts.push(el("p", {}, el("strong", { text: res.name || "?" }),
      res.guilds.length ? ` · ${res.guilds.join(", ")}` : ""));
    if (res.person) {
      const p = res.person;
      parts.push(el("div", { class: p.block ? "warn" : "hint" },
        fmt(p.home ? t.testPersonHome : t.testPersonAway, { person: p.name }),
        ` ${p.block ? fmt(t.testBlocked, { reason: p.block }) : t.testUnlockOk}`,
        p.phone ? ` ${t.testPhone}` : ""));
    }
    if (!res.guilds.length) parts.push(el("div", { class: "warn", text: t.testNotMember }));
    if (res.admin) parts.push(el("div", { class: "hint", text: t.testAdmin }));
    const ruled = new Set(this._roleIds());
    if (res.roles.length) {
      parts.push(el("h4", { text: t.testRoles }), el("div", { class: "chips" }, res.roles.map((rid) => {
        const info = this._roleInfo(rid);
        return el("span", { class: ruled.has(rid) ? "chip checked" : "chip" },
          el("span", { class: "dot", style: `background:${roleColor(info)}` }), info ? info.name : rid);
      })));
    }
    if (!res.admin && !res.buttons.length && !res.entities.length) {
      parts.push(el("p", { text: t.testNothing }));
    } else if (!res.admin) {
      const label = new Map(d.buttons.map((b) => [b.custom_id, b.label || b.custom_id]));
      const name = new Map(d.entities.map((e) => [e.entity_id, e.name || e.entity_id]));
      const list = (items, show) => {
        const ul = el("ul", {}, items.slice(0, 50).map((x) => el("li", { text: show(x) })));
        if (items.length > 50) ul.append(el("li", { class: "help", text: fmt(t.more, { n: items.length - 50 }) }));
        return ul;
      };
      parts.push(el("h4", { text: fmt(t.countButtons, { n: res.buttons.length }) }), list(res.buttons, (b) => label.get(b) || b));
      parts.push(el("h4", { text: fmt(t.countEntities, { n: res.entities.length }) }), list(res.entities, (e) => name.get(e) || e));
    }
    parts.push(el("div", { class: "help", text: d.slash ? t.testSlashOn : t.testSlashOff }));
    box.replaceChildren(el("div", { class: "result" }, parts));
  }

  // ---------- links to HA people ----------

  // A link says who a Discord user is in Home Assistant. It gives no rights.
  _personSelect(value, onchange) {
    const t = this._t;
    const d = this._data;
    return el("select", { onchange },
      value ? null : el("option", { value: "", text: t.choosePerson }),
      d.persons.map((p) => el("option", { value: p.entity_id, text: p.name, selected: p.entity_id === value })),
      value && !d.persons.some((p) => p.entity_id === value) ? el("option", { value, text: value, selected: true }) : null);
  }

  // Person whose name matches this Discord name (whole name or first word), for a suggestion.
  _matchPerson(name) {
    const norm = (x) => String(x || "").trim().toLowerCase();
    const n = norm(name);
    if (!n) return null;
    return this._data.persons.find((p) => {
      const pn = norm(p.name);
      return pn === n || pn.split(/\s+/)[0] === n.split(/[\s._#-]+/)[0];
    }) || null;
  }

  async _fetchName(id) {
    const d = this._data;
    if (id in d.names) return;
    try {
      Object.assign(d.names, await this._hass.callWS({ type: "discord_plus/user_names", ids: [id] }));
    } catch (err) {
      d.names[id] = null;
    }
    this._render();
  }

  _link(id, person) {
    this._data.people[id] = { person, home_only: false };
    this._data.requests = this._data.requests.filter((r) => r.id !== id);
    this._markDirty();
    this._render();
    this._fetchName(id);
  }

  _linkRules(id, link) {
    const t = this._t;
    const d = this._data;
    const changed = () => this._markDirty();
    const count = [link.home_only, link.someone_home, (link.zones || []).length, link.quiet_from, link.phone,
      link.approval, link.pin_set || link.pin].filter(Boolean).length;
    const quiet = (key) => el("input", { type: "time", value: link[key] || "",
      onchange: (e) => { if (e.target.value) link[key] = e.target.value; else delete link[key]; changed(); } });
    const box = (key, label, help) => el("label", { class: "check" },
      el("input", { type: "checkbox", checked: Boolean(link[key]), onchange: (e) => { link[key] = e.target.checked; changed(); } }),
      el("span", {}, label, help ? el("span", { class: "help", text: help }) : null));
    return el("details", { class: "linkrules", open: this._openLink === id, ontoggle: (e) => { if (e.target.open) this._openLink = id; } },
      el("summary", { text: count ? fmt(t.linkRulesOn, { n: count }) : t.linkRules }),
      el("div", { class: "help", text: t.linkRulesHelp }),
      box("home_only", t.homeOnly, t.homeOnlyHelp),
      box("someone_home", t.someoneHome, t.someoneHomeHelp),
      d.zones.length ? el("div", {},
        el("h4", { text: t.blockedZones }),
        el("div", { class: "chips" }, d.zones.map((z) => {
          const on = (link.zones || []).includes(z.entity_id);
          return el("span", { class: on ? "chip checked" : "chip", text: z.name, onclick: () => {
            link.zones = on ? link.zones.filter((x) => x !== z.entity_id) : [...(link.zones || []), z.entity_id];
            changed(); this._render();
          } });
        }))) : null,
      el("h4", { text: t.quietHours }),
      el("div", { class: "row" }, quiet("quiet_from"), el("span", { text: "–" }), quiet("quiet_to")),
      el("div", { class: "help", text: t.quietHoursHelp }),
      el("h4", { text: t.phoneConfirm }),
      el("select", { onchange: (e) => { if (e.target.value) link.phone = e.target.value; else delete link.phone; changed(); } },
        el("option", { value: "", text: t.phoneNone }),
        d.phones.map((ph) => el("option", { value: ph, text: ph.replace(/^mobile_app_/, ""), selected: ph === link.phone })),
        link.phone && !d.phones.includes(link.phone) ? el("option", { value: link.phone, text: link.phone, selected: true }) : null),
      el("div", { class: "help", text: d.phones.length ? t.phoneConfirmHelp : t.noPhones }),
      box("approval", t.approval, t.approvalHelp),
      el("h4", { text: t.pin }),
      el("div", { class: "row" },
        el("input", { type: "password", inputmode: "numeric", autocomplete: "new-password", maxlength: 12,
          placeholder: link.pin_set ? t.pinSet : t.pinNone, value: link.pin || "",
          onchange: (e) => {
            const pin = e.target.value.trim();
            if (/^\d{4,12}$/.test(pin)) link.pin = pin; else delete link.pin;
            if (pin && !link.pin) e.target.value = "";
            changed();
          } }),
        link.pin_set || link.pin ? el("button", { class: "text", text: t.pinRemove,
          onclick: () => { delete link.pin; delete link.pin_set; changed(); this._render(); } }) : null),
      el("div", { class: "help", text: t.pinHelp }),
    );
  }

  _peopleCard() {
    const t = this._t;
    const d = this._data;
    const nameOf = (id) => d.names[id];

    const rows = el("div", { class: "people" }, Object.entries(d.people).map(([id, link]) => {
      const name = nameOf(id);
      return el("div", { class: "person link" },
        el("div", { class: "linkhead" },
          el("span", { class: "who" },
            el("span", { class: name ? "name" : "name unknown", text: name || (id in d.names ? t.adminUnknown : "…") }),
            el("span", { class: "mono", text: id })),
          this._personSelect(link.person, (e) => { link.person = e.target.value; this._markDirty(); }),
          el("button", { class: "danger", text: t.unlink,
            onclick: () => { delete d.people[id]; this._markDirty(); this._render(); } })),
        this._linkRules(id, link),
      );
    }));

    // /link requests from Discord, each with the best matching person already chosen.
    const requests = d.requests.length ? el("div", { class: "requests" },
      el("h4", { text: t.requestsTitle }),
      d.requests.map((r) => {
        let chosen = (this._matchPerson(r.name) || {}).entity_id || "";
        return el("div", { class: "person" },
          el("span", { class: "who" }, el("span", { class: "name", text: r.name }), el("span", { class: "mono", text: r.id })),
          this._personSelect(chosen, (e) => { chosen = e.target.value; }),
          el("button", { text: t.linkAdd, onclick: () => { if (chosen) this._link(r.id, chosen); } }),
          el("button", { class: "text", text: t.reject, onclick: async () => {
            try { await this._hass.callWS({ type: "discord_plus/dismiss_link_request", user_id: r.id }); } catch (err) { /* gone already */ }
            d.requests = d.requests.filter((x) => x.id !== r.id);
            this._render();
          } }));
      })) : null;

    // Known Discord users (admins, users with rights) whose name looks like an HA person.
    const linked = new Set(Object.keys(d.people));
    const asked = new Set(d.requests.map((r) => r.id));
    const suggestions = Object.entries(d.names)
      .filter(([id, name]) => name && !linked.has(id) && !asked.has(id))
      .map(([id, name]) => [id, name, this._matchPerson(name)])
      .filter(([, , person]) => person && !Object.values(d.people).some((l) => l.person === person.entity_id));
    const suggest = suggestions.length ? el("div", { class: "chips", style: "margin:8px 0" },
      suggestions.map(([id, name, person]) => el("span", { class: "chip", text: fmt(t.suggestLink, { user: name, person: person.name }),
        onclick: () => this._link(id, person.entity_id) }))) : null;

    const error = el("div", { class: "warn hidden" });
    const input = el("input", { type: "text", inputMode: "numeric", placeholder: t.adminPlaceholder });
    let chosen = "";
    const add = () => {
      const id = input.value.trim();
      if (!USER_ID.test(id) || !chosen) {
        error.textContent = USER_ID.test(id) ? t.choosePerson : t.adminInvalid;
        error.classList.remove("hidden");
        return;
      }
      this._link(id, chosen);
    };
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") add(); });

    return el("div", { class: "card" },
      el("h2", { text: t.peopleTitle }),
      el("div", { class: "help", text: t.peopleHelp }),
      requests,
      rows,
      suggest,
      d.persons.length
        ? el("div", { class: "row" }, input, this._personSelect("", (e) => { chosen = e.target.value; }),
          el("button", { text: t.linkAdd, onclick: add }))
        : el("div", { class: "hint", text: t.noPersons }),
      error,
      el("div", { class: "help", text: d.slash ? t.linkCommandOn : t.linkCommandOff }),
    );
  }

  // ---------- /ha ----------

  // ---------- tabs ----------

  _tabs() {
    const t = this._t;
    const set = (tab) => {
      this._tab = tab;
      try { localStorage.setItem("discord_plus_tab", tab); } catch (e) { /* private mode */ }
      this._render();
    };
    const tabs = [["rights", t.tabRights], ["links", t.tabLinks], ["activity", t.tabActivity], ["tools", t.tabTools]];
    return el("div", { class: "tabs" }, tabs.map(([key, text]) =>
      el("button", { class: this._tab === key ? "on" : "", text, onclick: () => set(key) })));
  }

  // ---------- copy rights, several at once, limits ----------

  _copyRights(fromId, toId) {
    const d = this._data;
    const [src, esrc] = this._rule(fromId);
    const [dst, edst] = this._rule(toId);
    dst.allow = [...new Set([...dst.allow, ...src.allow])];
    for (const key of ["entities", "areas", "domains", "labels"]) edst[key] = [...new Set([...edst[key], ...esrc[key]])];
    edst.sensitive = edst.sensitive || esrc.sensitive;
    if (d.limits[fromId] && !d.limits[toId]) d.limits[toId] = JSON.parse(JSON.stringify(d.limits[fromId]));
  }

  _copyFrom(roleId) {
    const t = this._t;
    const others = this._roleIds().filter((id) => id !== roleId);
    if (!others.length) return null;
    return el("div", { class: "row", style: "margin:8px 0" },
      el("select", {
        style: "width:auto;flex:0 1 320px",
        onchange: (e) => {
          if (!e.target.value) return;
          this._copyRights(e.target.value, roleId);
          this._markDirty();
          this._render();
        },
      },
      el("option", { value: "", text: t.copyFrom }),
      others.map((id) => el("option", { value: id, text: this._roleName(id) }))));
  }

  _bulkBar(ids) {
    const t = this._t;
    const d = this._data;
    const chosen = [...this._bulk].filter((id) => ids.includes(id));
    const apply = (fn) => { for (const id of chosen) fn(id); this._markDirty(); this._render(); };
    const action = el("select", {
      onchange: (e) => {
        const v = e.target.value;
        if (!v) return;
        if (v.startsWith("tpl:")) {
          const tpl = TEMPLATES.find((x) => x.key === v.slice(4));
          apply((id) => {
            const [rule, erule] = this._rule(id);
            if (tpl.buttons) { if (!rule.allow.includes(ALL)) rule.allow.push(ALL); return; }
            const add = tpl.safe ? d.domains.filter((dom) => !d.sensitive.has(dom)) : tpl.domains.filter((dom) => d.domains.includes(dom));
            for (const dom of add) if (!erule.domains.includes(dom)) erule.domains.push(dom);
          });
        } else if (v.startsWith("copy:")) {
          const from = v.slice(5);
          apply((id) => { if (id !== from) this._copyRights(from, id); });
        } else if (v === "clearlimits") {
          apply((id) => { delete d.limits[id]; });
        }
      },
    },
    el("option", { value: "", text: t.bulkApply }),
    TEMPLATES.map((tpl) => el("option", { value: `tpl:${tpl.key}`, text: `+ ${t[tpl.key]}` })),
    ids.map((id) => el("option", { value: `copy:${id}`, text: `${t.copyFrom} ${this._roleName(id)}` })),
    el("option", { value: "clearlimits", text: t.limitsClear }));
    return el("div", { class: "bulk" },
      el("span", { text: fmt(t.bulkSelected, { n: chosen.length }) }),
      action,
      el("button", { class: "text", text: t.bulkClear, onclick: () => { this._bulk.clear(); this._render(); } }));
  }

  _limitsPart(roleId, changed) {
    const t = this._t;
    const d = this._data;
    const get = () => d.limits[roleId] || {};
    const set = (patch) => {
      const next = { ...get(), ...patch };
      for (const [k, v] of Object.entries(next)) if (v === "" || v === null || (Array.isArray(v) && !v.length)) delete next[k];
      if (Object.keys(next).length) d.limits[roleId] = next; else delete d.limits[roleId];
      changed();
    };
    const limit = get();
    const dayFmt = new Intl.DateTimeFormat(this._hass.language || undefined, { weekday: "short" });
    // 2024-01-01 was a Monday: day 1..7 = Monday..Sunday, as isoweekday in the backend.
    const dayName = (n) => dayFmt.format(new Date(2024, 0, n));
    const days = new Set(limit.days || []);
    const channels = new Set(limit.channels || []);
    const multiGuild = new Set(d.channels.map((c) => c.guild)).size > 1;
    const channelList = el("div", { class: "chips" }, d.channels.map((c) => el("label", {
      class: channels.has(c.id) ? "chip checked" : "chip",
    },
    el("input", {
      type: "checkbox", checked: channels.has(c.id),
      onchange: (e) => {
        if (e.target.checked) channels.add(c.id); else channels.delete(c.id);
        e.target.parentNode.classList.toggle("checked", e.target.checked);
        set({ channels: [...channels] });
      },
    }),
    `#${c.name}${multiGuild ? ` (${c.guild})` : ""}`)));
    return el("details", { open: Boolean(d.limits[roleId]) },
      el("summary", { text: d.limits[roleId] ? `${t.limitsTitle} ✓` : t.limitsTitle }),
      el("div", { class: "help", text: t.limitsHelp }),
      el("div", { class: "limits" },
        el("div", { class: "row" },
          el("span", { text: t.limitTime }),
          el("input", { type: "time", value: limit.from || "", onchange: (e) => set({ from: e.target.value }) }),
          "–",
          el("input", { type: "time", value: limit.to || "", onchange: (e) => set({ to: e.target.value }) })),
        el("div", { class: "row" },
          el("span", { text: t.limitDays }),
          [1, 2, 3, 4, 5, 6, 7].map((n) => el("label", { class: days.has(n) ? "chip checked" : "chip" },
            el("input", {
              type: "checkbox", checked: days.has(n),
              onchange: (e) => {
                if (e.target.checked) days.add(n); else days.delete(n);
                e.target.parentNode.classList.toggle("checked", e.target.checked);
                set({ days: [...days].sort() });
              },
            }), dayName(n)))),
        el("div", { class: "row" },
          el("span", { text: t.limitUntil }),
          el("input", {
            type: "datetime-local", value: toLocalInput(limit.until),
            onchange: (e) => set({ until: fromLocalInput(e.target.value) }),
          }),
          limitExpired(limit) ? el("span", { class: "warn", text: t.badgeExpired }) : null),
        d.channels.length ? el("div", {}, el("h4", { text: t.limitChannels }), channelList) : null));
  }

  // ---------- activity and security ----------

  _activityCard() {
    const t = this._t;
    const d = this._data;
    const kinds = { click: t.kindClick, poll_vote: t.kindPollVote, message: t.kindMessage, reaction: t.kindReaction, command: t.kindCommand, denied: t.kindDenied };
    const when = new Intl.DateTimeFormat(this._hass.language || undefined, { dateStyle: "short", timeStyle: "short" });
    const rows = d.activity.map((i) => el("tr", { class: i.kind === "denied" ? "denied" : "" },
      el("td", { class: "when", text: when.format(new Date(i.time)) }),
      el("td", { text: kinds[i.kind] || i.kind }),
      el("td", { text: i.user }),
      el("td", { text: i.what })));
    return el("div", { class: "card" },
      el("div", { class: "row", style: "justify-content:space-between" },
        el("h2", { text: t.activityTitle }),
        el("button", { class: "text", text: t.refresh, onclick: () => this._load() })),
      el("div", { class: "help", text: t.activityHelp }),
      rows.length ? el("div", { class: "mwrap" }, el("table", { class: "log" }, rows)) : el("p", { text: t.activityEmpty }));
  }

  _securityCard() {
    const t = this._t;
    const sec = this._data.security || {};
    const items = [];
    const add = (level, text) => items.push(el("span", { class: `pill ${level}`, text }));
    if (sec.bot_public === true) add("bad", t.secPublicBad);
    else if (sec.bot_public === false) add("ok", t.secPublicOk);
    for (const g of sec.guilds || []) {
      add(g.mfa ? "ok" : "warn", fmt(g.mfa ? t.secMfaOk : t.secMfaBad, { guild: g.name }));
      add(g.verification >= 2 ? "ok" : "warn", fmt(g.verification >= 2 ? t.secVerifyOk : t.secVerifyLow, { guild: g.name }));
    }
    if ((sec.everyone_rules || []).length) add("warn", t.secEveryone);
    add((sec.all_buttons_rules || []).length ? "warn" : "ok",
      (sec.all_buttons_rules || []).length ? fmt(t.secAllButtons, { names: sec.all_buttons_rules.join(", ") }) : t.secAllButtonsNone);
    add((sec.sensitive_rules || []).length ? "warn" : "ok",
      (sec.sensitive_rules || []).length ? fmt(t.secSensitive, { names: sec.sensitive_rules.join(", ") }) : t.secSensitiveNone);
    if (sec.assist) add("warn", t.secAssist);
    add(sec.pins || sec.approval ? "ok" : "", fmt(t.secPins, { pins: sec.pins || 0, approval: sec.approval || 0 }));
    return el("div", { class: "card" },
      el("h2", { text: t.securityTitle }),
      el("div", { class: "help", text: t.securityHelp }),
      el("div", { class: "checks" }, items));
  }

  // ---------- tools: message builder, export and import ----------

  _builderCard() {
    const t = this._t;
    const b = this._builder = this._builder || { channel: "", message: "", buttons: "" };
    const yaml = el("pre", { class: "yaml" });
    const status = el("span", { class: "help" });
    const data = () => {
      const out = { channel_id: b.channel.trim(), message: b.message };
      const buttons = b.buttons.split("\n").map((line) => line.split("|").map((x) => x.trim())).filter((p) => p[0]);
      if (buttons.length) {
        out.buttons = buttons.map(([label, id, style]) => {
          const button = { label };
          if (/^https?:\/\//.test(id || "")) button.url = id;
          else if ((id || "").includes(".") && style) { button.entity_id = id; button.action = style; return button; }
          else button.custom_id = id || label.toLowerCase().replace(/[^a-z0-9]+/g, "_");
          if (style && !button.url) button.style = style;
          return button;
        });
      }
      return out;
    };
    const draw = () => {
      yaml.textContent = `action: discord_plus.send_message\ndata:\n${toYaml(data(), "  ")}`;
    };
    const field = (key, node) => {
      node.value = b[key];
      node.addEventListener("input", (e) => { b[key] = e.target.value; draw(); });
      return node;
    };
    draw();
    return el("div", { class: "card" },
      el("h2", { text: t.builderTitle }),
      el("div", { class: "help", text: t.builderHelp }),
      el("h4", { text: t.bChannel }),
      field("channel", el("input", { type: "text", inputMode: "numeric", placeholder: "123456789012345678" })),
      el("h4", { text: t.bMessage }),
      field("message", el("textarea", {})),
      el("h4", { text: t.bButtons }),
      field("buttons", el("textarea", { placeholder: t.bButtonsPlaceholder })),
      yaml,
      el("div", { class: "row" },
        el("button", {
          class: "text", text: t.bCopy,
          onclick: async () => {
            try { await navigator.clipboard.writeText(yaml.textContent); status.textContent = t.bCopied; } catch (e) { status.textContent = t.error; }
          },
        }),
        el("button", {
          text: t.bSend,
          onclick: async () => {
            status.textContent = t.loading;
            try {
              await this._hass.callService("discord_plus", "send_message", data());
              status.textContent = t.bSent;
            } catch (err) {
              status.textContent = `${t.error}: ${err.message || err.code || err}`;
            }
          },
        }),
        status));
  }

  _backupCard() {
    const t = this._t;
    const d = this._data;
    const status = el("span", { class: "help" });
    const exportIt = () => {
      const blob = new Blob([JSON.stringify({
        discord_plus: 1, admins: d.admins, rules: d.rules, entity_rules: d.entityRules,
        limits: d.limits, people: d.people, slash_command: d.slash, assist: d.assist,
      }, null, 2)], { type: "application/json" });
      const a = el("a", { href: URL.createObjectURL(blob), download: "discord-plus-settings.json" });
      this.shadowRoot.append(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    };
    const file = el("input", {
      type: "file", accept: "application/json,.json", class: "hidden",
      onchange: async (e) => {
        const f = e.target.files && e.target.files[0];
        if (!f) return;
        try {
          const data = JSON.parse(await f.text());
          if (data.discord_plus !== 1 || !Array.isArray(data.admins) || typeof data.rules !== "object") throw new Error("format");
          d.admins = data.admins.map(String).filter((id) => USER_ID.test(id));
          d.rules = data.rules || {};
          d.entityRules = data.entity_rules || {};
          d.limits = data.limits || {};
          // PIN hashes are never exported; existing PINs stay ("pin_set").
          d.people = data.people || d.people;
          d.slash = Boolean(data.slash_command);
          d.assist = Boolean(data.assist);
          this._markDirty();
          this._render();
          this._status = t.importDone;
          this._renderSavebar();
        } catch (err) {
          status.textContent = t.importBad;
        }
        e.target.value = "";
      },
    });
    return el("div", { class: "card" },
      el("h2", { text: t.backupTitle }),
      el("div", { class: "help", text: t.backupHelp }),
      el("div", { class: "row" },
        el("button", { text: t.exportBtn, onclick: exportIt }),
        el("button", { class: "text", text: t.importBtn, onclick: () => file.click() }),
        file,
        status));
  }

  _slashCard() {
    const t = this._t;
    const d = this._data;
    return el("div", { class: "card" },
      el("h2", { text: t.slash }),
      el("label", { class: "check" },
        el("input", {
          type: "checkbox", checked: d.slash,
          onchange: (e) => { d.slash = e.target.checked; this._markDirty(); },
        }),
        el("span", {}, t.slashLabel, el("span", { class: "help", text: t.slashHelp }))),
      el("label", { class: "check" },
        el("input", {
          type: "checkbox", checked: d.assist,
          onchange: (e) => { d.assist = e.target.checked; this._markDirty(); },
        }),
        el("span", {}, t.assistLabel, el("span", { class: "help", text: t.assistHelp }))),
    );
  }
}

customElements.define("discord-plus-panel", DiscordPlusPanel);
