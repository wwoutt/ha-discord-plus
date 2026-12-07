// Discord Plus: zijbalkpaneel voor beheerders en rechten per Discord-rol
// (tabbladen Knoppen, Entiteiten en Instellingen).
// Geen build-stap en geen externe libraries. Data van Discord (rolnamen) komt
// alleen via textContent in de pagina, nooit via innerHTML.

const TEXT = {
  nl: {
    title: "Discord Plus",
    intro: "Bepaal wie op Discord-knoppen mag drukken. Beheerders mogen alles; per Discord-rol vink je aan welke knoppen die rol mag gebruiken.",
    admins: "Beheerders",
    adminsHelp: "Discord-gebruikers-ID's, komma-gescheiden. Mogen alle knoppen en alle bedienbare entiteiten gebruiken. Minstens één verplicht.",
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
    tabButtons: "Knoppen",
    tabEntities: "Entiteiten",
    tabSettings: "Instellingen",
    entitiesIntro: "Bepaal per Discord-rol welke Home Assistant-entiteiten die rol mag bedienen: via bedieningsknoppen (entity_id + action), het bedieningspaneel-bericht (discord_plus.send_control_panel) of /ha. Beheerders mogen alle bedienbare entiteiten.",
    entityRoles: "Rollen en entiteiten",
    noEntityRules: "Nog geen rollen toegevoegd: alleen beheerders kunnen entiteiten bedienen.",
    domains: "Domeinen",
    areas: "Ruimtes",
    labels: "Labels",
    entities: "Losse entiteiten",
    filter: "Zoeken op naam of entity_id…",
    sensitive: "Ook gevoelige domeinen (gordijnen/rolluiken, sloten) via domein, ruimte of label",
    sensitiveHelp: "Los aangevinkte entiteiten mogen altijd, ook als ze gevoelig zijn.",
    count: (n) => `${n} entiteit${n === 1 ? "" : "en"} bedienbaar`,
    via: { area: "via ruimte", domain: "via domein", label: "via label" },
    noArea: "geen ruimte",
    more: (n) => `…en nog ${n}. Verfijn de zoekopdracht.`,
    slash: "Slash-commando /ha",
    slashLabel: "/ha aanzetten op mijn Discord-servers",
    slashHelp: "Registreert alleen /ha (andere commando's blijven staan). In de keuzelijst ziet iemand alleen wat die mag bedienen. Uitzetten verwijdert /ha weer. Werkt /ha niet, nodig de bot dan opnieuw uit met de scope applications.commands.",
  },
  en: {
    title: "Discord Plus",
    intro: "Choose who may press Discord buttons. Admins may use every button; per Discord role you tick which buttons that role may use.",
    admins: "Admins",
    adminsHelp: "Discord user IDs, comma separated. May use every button and control every supported entity. At least one is required.",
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
    tabButtons: "Buttons",
    tabEntities: "Entities",
    tabSettings: "Settings",
    entitiesIntro: "Choose per Discord role which Home Assistant entities that role may control: through control buttons (entity_id + action), the control panel message (discord_plus.send_control_panel) or /ha. Admins may control every supported entity.",
    entityRoles: "Roles and entities",
    noEntityRules: "No roles added yet: only admins can control entities.",
    domains: "Domains",
    areas: "Areas",
    labels: "Labels",
    entities: "Single entities",
    filter: "Search by name or entity_id…",
    sensitive: "Also sensitive domains (covers, locks) through domain, area or label",
    sensitiveHelp: "Entities ticked one by one are always allowed, even sensitive ones.",
    count: (n) => `${n} entit${n === 1 ? "y" : "ies"} controllable`,
    via: { area: "via area", domain: "via domain", label: "via label" },
    noArea: "no area",
    more: (n) => `…and ${n} more. Refine the search.`,
    slash: "Slash command /ha",
    slashLabel: "Enable /ha on my Discord servers",
    slashHelp: "Registers only /ha (other commands stay). People only see what they may control in the suggestions. Disabling removes /ha again. If /ha does not work, re-invite the bot with the applications.commands scope.",
  },
};

const MAX_LIST = 200;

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
  .tabs { display: flex; gap: 4px; border-bottom: 1px solid var(--divider-color); overflow-x: auto; }
  .tabs button { background: transparent; color: var(--secondary-text-color); border-radius: 0; border-bottom: 2px solid transparent; padding: 10px 16px; }
  .tabs button.active { color: var(--primary-color); border-bottom-color: var(--primary-color); }
  .rolehead { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .rolehead .name { font-weight: 500; flex: 1 1 auto; }
  .badge { font-size: 12px; padding: 2px 8px; border-radius: 10px; background: var(--secondary-background-color); color: var(--secondary-text-color); }
  h3 { margin: 14px 0 6px; font-size: 14px; font-weight: 500; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .chip { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px 4px 6px; border: 1px solid var(--divider-color); border-radius: 16px; font-size: 14px; cursor: pointer; }
  .chip.sens { border-color: var(--warning-color, #f57c00); }
  .check { display: flex; align-items: flex-start; gap: 8px; margin: 10px 0 0; font-size: 14px; cursor: pointer; }
  .list { max-height: 300px; overflow-y: auto; border: 1px solid var(--divider-color); border-radius: 6px; margin-top: 6px; }
  .item { display: flex; align-items: center; gap: 8px; padding: 6px 8px; border-bottom: 1px solid var(--divider-color); font-size: 14px; }
  .item:last-child { border-bottom: none; }
  .item .main { flex: 1 1 auto; min-width: 0; }
  .item .eid { display: block; font-family: monospace; font-size: 11px; color: var(--secondary-text-color); overflow-wrap: anywhere; }
  .check .help { display: block; margin: 2px 0 0; }
  .item .why { font-size: 12px; color: var(--secondary-text-color); white-space: nowrap; }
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

function entityReason(rule, entity, sensitive) {
  // Zelfde als may_control in de backend, zonder de beheerder-regel.
  if (rule.entities.includes(entity.entity_id)) return "explicit";
  if (sensitive.has(entity.domain) && !rule.sensitive) return null;
  if (entity.area && rule.areas.includes(entity.area)) return "area";
  if (rule.domains.includes(entity.domain)) return "domain";
  if (entity.labels.some((l) => rule.labels.includes(l))) return "label";
  return null;
}

class DiscordPlusPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._loaded = false;
    this._data = null;
    this._dirty = false;
    this._tab = "buttons";
    this._filters = {};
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
        entityRules: JSON.parse(JSON.stringify(data.entity_rules || {})),
        slash: Boolean(data.slash_command),
        entities: data.entities || [],
        areas: data.areas || [],
        labels: data.labels || [],
        domains: data.domains || [],
        sensitive: new Set(data.sensitive_domains || []),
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
        entity_rules: this._data.entityRules,
        slash_command: this._data.slash,
      });
      this._data.rules = result.rules;
      this._data.entityRules = result.entity_rules;
      this._data.slash = result.slash_command;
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

    const tabs = [["buttons", t.tabButtons], ["entities", t.tabEntities], ["settings", t.tabSettings]];
    content.append(el("div", { class: "tabs" }, tabs.map(([key, label]) => el("button", {
      text: label, class: this._tab === key ? "active" : "",
      onclick: () => { this._tab = key; this._render(); },
    }))));
    if (this._tab === "buttons") this._renderButtons(content);
    else if (this._tab === "entities") this._renderEntities(content);
    else this._renderSettings(content);

    // Opslaan
    this._saveBtn = el("button", { text: t.save, onclick: () => this._save() });
    content.append(el("div", { class: "savebar" }, this._saveBtn, this._statusEl));
    this._renderStatus();
  }

  _renderButtons(content) {
    const t = this._t;
    const d = this._data;
    content.append(el("p", { text: t.intro }));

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
    card.append(this._addRole(d.rules, (role) => ({ name: role.name, allow: [] })));
    content.append(card);

  }

  _renderSettings(content) {
    const t = this._t;
    const d = this._data;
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

    content.append(
      el("div", { class: "card" },
        el("h2", { text: t.slash }),
        el("label", { class: "check" },
          el("input", {
            type: "checkbox", checked: d.slash,
            onchange: (e) => { d.slash = e.target.checked; this._markDirty(); },
          }),
          el("span", { text: t.slashLabel }),
        ),
        el("div", { class: "help", text: t.slashHelp }),
      ),
    );
  }

  _addRole(rules, makeRule) {
    const t = this._t;
    const d = this._data;
    const available = d.roles.filter((r) => !(r.id in rules));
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
        rules[role.id] = makeRule(role);
        this._markDirty();
        this._render();
      },
    });
    select.addEventListener("change", () => { addBtn.disabled = !select.value; });
    return el("div", { class: "row" }, select, addBtn);
  }

  _roleLabel(roleId, rule) {
    const t = this._t;
    const d = this._data;
    const info = this._roleInfo(roleId);
    const color = info && info.color ? `#${info.color.toString(16).padStart(6, "0")}` : "var(--secondary-text-color)";
    if (info) rule.name = info.name; // naam bijwerken als de rol in Discord hernoemd is
    return [
      el("span", { class: "dot", style: `background:${color}` }),
      info ? info.name : rule.name,
      info && new Set(d.roles.map((r) => r.guild)).size > 1 ? el("span", { class: "guild", text: info.guild }) : null,
      !info && d.roles.length ? el("span", { class: "warn", text: t.notFound }) : null,
    ];
  }

  _renderEntities(content) {
    const t = this._t;
    const d = this._data;
    content.append(el("p", { text: t.entitiesIntro }));
    const ids = Object.keys(d.entityRules);
    if (d.rolesError || !ids.length) {
      content.append(el("div", { class: "card" },
        el("h2", { text: t.entityRoles }),
        d.rolesError ? el("div", { class: "warn", text: `${t.rolesError}: ${d.rolesError}` }) : null,
        ids.length ? null : el("p", { text: t.noEntityRules }),
      ));
    }
    for (const roleId of ids) content.append(this._entityRoleCard(roleId));
    content.append(el("div", { class: "card" }, this._addRole(d.entityRules, (role) => ({
      name: role.name, entities: [], areas: [], domains: [], labels: [], sensitive: false,
    }))));
  }

  _entityRoleCard(roleId) {
    const t = this._t;
    const d = this._data;
    const rule = d.entityRules[roleId];
    for (const key of ["entities", "areas", "domains", "labels"]) rule[key] = rule[key] || [];
    const badge = el("span", { class: "badge" });
    const list = el("div", { class: "list" });
    const update = () => {
      const n = d.entities.filter((e) => entityReason(rule, e, d.sensitive)).length;
      badge.textContent = t.count(n);
      this._renderEntityList(list, roleId);
    };
    const toggle = (key, value) => (e) => {
      rule[key] = rule[key].filter((v) => v !== value);
      if (e.target.checked) rule[key].push(value);
      this._markDirty();
      update();
    };
    const chips = (key, items) => el("div", { class: "chips" }, items.map(([value, label, sens]) =>
      el("label", { class: sens ? "chip sens" : "chip", title: value },
        el("input", { type: "checkbox", checked: rule[key].includes(value), onchange: toggle(key, value) }),
        label,
      )));

    const card = el("div", { class: "card" },
      el("div", { class: "rolehead" },
        el("span", { class: "name" }, this._roleLabel(roleId, rule)),
        badge,
        el("button", {
          class: "secondary", text: t.remove,
          onclick: () => { delete d.entityRules[roleId]; this._markDirty(); this._render(); },
        }),
      ),
      el("h3", { text: t.domains }),
      chips("domains", d.domains.map((dom) => [dom, d.sensitive.has(dom) ? `${dom} ⚠` : dom, d.sensitive.has(dom)])),
      d.areas.length ? el("h3", { text: t.areas }) : null,
      d.areas.length ? chips("areas", d.areas.map((a) => [a.id, a.name])) : null,
      d.labels.length ? el("h3", { text: t.labels }) : null,
      d.labels.length ? chips("labels", d.labels.map((l) => [l.id, l.name])) : null,
      el("label", { class: "check" },
        el("input", {
          type: "checkbox", checked: rule.sensitive,
          onchange: (e) => { rule.sensitive = e.target.checked; this._markDirty(); update(); },
        }),
        el("span", {}, t.sensitive, el("span", { class: "help", text: t.sensitiveHelp })),
      ),
      el("h3", { text: t.entities }),
      el("input", {
        type: "text", placeholder: t.filter, value: this._filters[roleId] || "",
        oninput: (e) => { this._filters[roleId] = e.target.value; this._renderEntityList(list, roleId); },
      }),
      list,
    );
    update();
    return card;
  }

  _renderEntityList(list, roleId) {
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
          type: "checkbox", checked: Boolean(reason), disabled: viaOther && !rule.entities.includes(e.entity_id),
          onchange: (ev) => {
            rule.entities = rule.entities.filter((x) => x !== e.entity_id);
            if (ev.target.checked) rule.entities.push(e.entity_id);
            this._markDirty();
            this._renderEntityList(list, roleId);
            list.closest(".card").querySelector(".badge").textContent =
              t.count(d.entities.filter((x) => entityReason(rule, x, d.sensitive)).length);
          },
        }),
        el("span", { class: "main" }, e.name || e.entity_id, el("span", { class: "eid", text: e.entity_id })),
        el("span", { class: "why", text: viaOther ? t.via[reason] : (e.area ? areaName.get(e.area) || e.area : t.noArea) }),
      );
    }));
    if (matches.length > MAX_LIST) list.append(el("div", { class: "item help", text: t.more(matches.length - MAX_LIST) }));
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
