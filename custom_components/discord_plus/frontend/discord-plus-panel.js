// Discord Plus: zijbalkpaneel voor beheerders en rechten per Discord-rol.
// Geen build-stap en geen externe libraries. Data van Discord (rolnamen) komt
// alleen via textContent in de pagina, nooit via innerHTML.

const TEXT = {
  nl: {
    title: "Discord Plus",
    intro: "Bepaal wie op Discord-knoppen mag drukken. Beheerders mogen alles; per Discord-rol vink je aan welke knoppen die rol mag gebruiken.",
    admins: "Beheerders",
    adminsHelp: "Discord-gebruikers-ID's, komma-gescheiden. Mogen alle knoppen gebruiken. Minstens één verplicht.",
    roles: "Rollen en knoppen",
    role: "Rol",
    patterns: "Extra patronen",
    patternsHelp: "bv. pb_* of licht_aan, komma-gescheiden",
    noButtons: "Nog geen knoppen bekend. Knoppen verschijnen hier zodra Discord Plus een bericht met knoppen verstuurt; tot dan kun je patronen gebruiken.",
    noRules: "Nog geen rollen toegevoegd: alleen beheerders kunnen knoppen gebruiken.",
    addRole: "Rol toevoegen",
    chooseRole: "Kies een rol…",
    remove: "Verwijderen",
    viaPattern: "Toegestaan via patroon",
    notFound: "niet (meer) gevonden in Discord",
    rolesError: "Kon de rollen niet ophalen uit Discord",
    save: "Opslaan",
    saved: "Opgeslagen. Wijzigingen werken meteen.",
    unsaved: "Niet-opgeslagen wijzigingen",
    loading: "Laden…",
    error: "Fout",
  },
  en: {
    title: "Discord Plus",
    intro: "Choose who may press Discord buttons. Admins may use every button; per Discord role you tick which buttons that role may use.",
    admins: "Admins",
    adminsHelp: "Discord user IDs, comma separated. May use every button. At least one is required.",
    roles: "Roles and buttons",
    role: "Role",
    patterns: "Extra patterns",
    patternsHelp: "e.g. pb_* or light_on, comma separated",
    noButtons: "No buttons known yet. Buttons show up here once Discord Plus sends a message with buttons; until then you can use patterns.",
    noRules: "No roles added yet: only admins can use buttons.",
    addRole: "Add role",
    chooseRole: "Choose a role…",
    remove: "Remove",
    viaPattern: "Allowed through pattern",
    notFound: "not found in Discord (anymore)",
    rolesError: "Could not load the roles from Discord",
    save: "Save",
    saved: "Saved. Changes apply right away.",
    unsaved: "Unsaved changes",
    loading: "Loading…",
    error: "Error",
  },
};

const STYLE = `
  :host { display: block; min-height: 100%; background: var(--primary-background-color); color: var(--primary-text-color); font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif); }
  .toolbar { display: flex; align-items: center; gap: 8px; height: 56px; padding: 0 16px; background: var(--app-header-background-color, var(--primary-color)); color: var(--app-header-text-color, #fff); font-size: 20px; }
  .content { max-width: 1100px; margin: 0 auto; padding: 16px; display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; }
  .card { min-width: 0; }
  .card { background: var(--card-background-color); border-radius: var(--ha-card-border-radius, 12px); border: 1px solid var(--divider-color); padding: 16px; }
  h2 { margin: 0 0 8px; font-size: 18px; font-weight: 500; }
  p, .help { color: var(--secondary-text-color); margin: 4px 0 8px; font-size: 14px; }
  input[type=text], select { box-sizing: border-box; width: 100%; padding: 8px; font: inherit; color: var(--primary-text-color); background: var(--input-fill-color, var(--secondary-background-color)); border: 1px solid var(--divider-color); border-radius: 6px; }
  .scroll { overflow-x: auto; }
  table { border-collapse: collapse; min-width: 100%; }
  th, td { border-bottom: 1px solid var(--divider-color); padding: 8px; text-align: center; vertical-align: middle; }
  th:first-child, td:first-child { text-align: left; position: sticky; left: 0; background: var(--card-background-color); }
  th .code { display: block; font-family: monospace; font-size: 11px; color: var(--secondary-text-color); font-weight: normal; }
  td.patterns { min-width: 180px; }
  .dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 6px; vertical-align: middle; }
  .guild, .warn { display: block; font-size: 12px; color: var(--secondary-text-color); }
  .warn { color: var(--warning-color, #f57c00); }
  .row { display: flex; gap: 8px; align-items: center; margin-top: 12px; flex-wrap: wrap; }
  .row select { flex: 1 1 220px; width: auto; }
  button { font: inherit; border: none; border-radius: 6px; padding: 8px 14px; cursor: pointer; background: var(--primary-color); color: var(--text-primary-color, #fff); }
  button.secondary { background: transparent; color: var(--error-color, #db4437); padding: 4px 8px; }
  button:disabled { opacity: .5; cursor: default; }
  .savebar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
  .status { font-size: 14px; color: var(--secondary-text-color); }
  .status.err { color: var(--error-color, #db4437); }
  input[type=checkbox] { width: 18px; height: 18px; cursor: pointer; }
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

function patternMatches(pattern, value) {
  // Zelfde als fnmatchcase in de backend voor * en ?.
  const re = pattern.replace(/[.+^${}()|[\]\\]/g, "\\$&").replace(/\*/g, ".*").replace(/\?/g, ".");
  return new RegExp(`^${re}$`).test(value);
}

const splitList = (text) => text.split(/[,;\n]/).map((s) => s.trim()).filter(Boolean);

class DiscordPlusPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._loaded = false;
    this._data = null;
    this._dirty = false;
  }

  set hass(hass) {
    this._hass = hass;
    if (this._menu) this._menu.hass = hass;
    if (!this._loaded) {
      this._loaded = true;
      this._t = TEXT[(hass.language || "en").startsWith("nl") ? "nl" : "en"];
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
      const data = await this._hass.callWS({ type: "discord_plus/get_permissions" });
      this._data = {
        admins: data.admins.join(", "),
        rules: JSON.parse(JSON.stringify(data.rules || {})),
        buttons: data.buttons || [],
        roles: data.roles || [],
        rolesError: data.roles_error,
      };
      this._status = "";
    } catch (err) {
      this._status = `${this._t.error}: ${err.message || err.code || err}`;
      this._statusErr = true;
    }
    this._render();
  }

  _markDirty() {
    this._dirty = true;
    this._status = this._t.unsaved;
    this._statusErr = false;
    this._renderStatus();
  }

  async _save() {
    this._saveBtn.disabled = true;
    try {
      const result = await this._hass.callWS({
        type: "discord_plus/save_permissions",
        admins: splitList(this._data.admins),
        rules: this._data.rules,
      });
      this._data.rules = result.rules;
      this._dirty = false;
      this._status = this._t.saved;
      this._statusErr = false;
      this._render();
    } catch (err) {
      this._status = `${this._t.error}: ${err.message || err.code || err}`;
      this._statusErr = true;
      this._renderStatus();
    } finally {
      if (this._saveBtn) this._saveBtn.disabled = false;
    }
  }

  _roleInfo(roleId) {
    return this._data.roles.find((r) => r.id === roleId);
  }

  _renderStatus() {
    if (!this._statusEl) return;
    this._statusEl.textContent = this._status || "";
    this._statusEl.className = this._statusErr ? "status err" : "status";
  }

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
    this._statusEl = el("span", { class: "status" });

    if (!this._data) {
      content.append(el("div", { class: "card" }, this._status ? this._statusEl : el("p", { text: t.loading })));
      this._renderStatus();
      return;
    }
    const d = this._data;

    content.append(el("p", { text: t.intro }));

    // Beheerders
    content.append(
      el("div", { class: "card" },
        el("h2", { text: t.admins }),
        el("div", { class: "help", text: t.adminsHelp }),
        el("input", {
          type: "text", value: d.admins, inputMode: "numeric",
          oninput: (e) => { d.admins = e.target.value; this._markDirty(); },
        }),
      ),
    );

    // Rollen en knoppen
    const card = el("div", { class: "card" }, el("h2", { text: t.roles }));
    if (d.rolesError) card.append(el("div", { class: "warn", text: `${t.rolesError}: ${d.rolesError}` }));
    if (!d.buttons.length) card.append(el("p", { text: t.noButtons }));

    const ruleIds = Object.keys(d.rules);
    if (!ruleIds.length) {
      card.append(el("p", { text: t.noRules }));
    } else {
      const head = el("tr", {},
        el("th", { text: t.role }),
        d.buttons.map((b) => el("th", {}, b.label || b.custom_id, el("span", { class: "code", text: b.custom_id }))),
        el("th", {}, t.patterns, el("span", { class: "code", text: t.patternsHelp })),
        el("th", {}),
      );
      const rows = ruleIds.map((roleId) => this._ruleRow(roleId));
      card.append(el("div", { class: "scroll" }, el("table", {}, el("thead", {}, head), el("tbody", {}, rows))));
    }

    // Rol toevoegen
    const available = d.roles.filter((r) => !(r.id in d.rules));
    const multiGuild = new Set(d.roles.map((r) => r.guild)).size > 1;
    const select = el("select", {},
      el("option", { value: "", text: t.chooseRole }),
      available.map((r) => el("option", { value: r.id, text: multiGuild ? `${r.name} (${r.guild})` : r.name })),
    );
    const addBtn = el("button", {
      text: t.addRole, disabled: true,
      onclick: () => {
        const role = this._roleInfo(select.value);
        if (!role) return;
        d.rules[role.id] = { name: role.name, allow: [] };
        this._markDirty();
        this._render();
      },
    });
    select.addEventListener("change", () => { addBtn.disabled = !select.value; });
    card.append(el("div", { class: "row" }, select, addBtn));
    content.append(card);

    // Opslaan
    this._saveBtn = el("button", { text: t.save, onclick: () => this._save() });
    content.append(el("div", { class: "savebar" }, this._saveBtn, this._statusEl));
    this._renderStatus();
  }

  _ruleRow(roleId) {
    const t = this._t;
    const d = this._data;
    const rule = d.rules[roleId];
    const known = new Set(d.buttons.map((b) => b.custom_id));
    const patterns = () => rule.allow.filter((p) => !known.has(p));
    const info = this._roleInfo(roleId);
    const name = info ? info.name : rule.name;
    const color = info && info.color ? `#${info.color.toString(16).padStart(6, "0")}` : "var(--secondary-text-color)";
    if (info) rule.name = info.name; // naam bijwerken als de rol in Discord hernoemd is

    const nameCell = el("td", {},
      el("span", { class: "dot", style: `background:${color}` }),
      name,
      info && new Set(d.roles.map((r) => r.guild)).size > 1 ? el("span", { class: "guild", text: info.guild }) : null,
      !info && d.roles.length ? el("span", { class: "warn", text: t.notFound }) : null,
    );

    const buttonCells = d.buttons.map((b) => {
      const exact = rule.allow.includes(b.custom_id);
      const via = patterns().find((p) => patternMatches(p, b.custom_id));
      const box = el("input", {
        type: "checkbox",
        checked: exact || Boolean(via),
        disabled: !exact && Boolean(via),
        title: !exact && via ? `${t.viaPattern} ${via}` : b.custom_id,
        onchange: (e) => {
          rule.allow = rule.allow.filter((p) => p !== b.custom_id);
          if (e.target.checked) rule.allow.push(b.custom_id);
          this._markDirty();
        },
      });
      return el("td", {}, box);
    });

    const patternInput = el("input", {
      type: "text", value: patterns().join(", "), placeholder: "pb_*",
      onchange: (e) => {
        const exacts = rule.allow.filter((p) => known.has(p));
        rule.allow = [...exacts, ...splitList(e.target.value).filter((p) => !exacts.includes(p))];
        this._markDirty();
        this._render(); // vinkjes 'via patroon' bijwerken
      },
    });

    const removeBtn = el("button", {
      class: "secondary", text: t.remove,
      onclick: () => { delete d.rules[roleId]; this._markDirty(); this._render(); },
    });

    return el("tr", {}, nameCell, buttonCells, el("td", { class: "patterns" }, patternInput), el("td", {}, removeBtn));
  }
}

customElements.define("discord-plus-panel", DiscordPlusPanel);
