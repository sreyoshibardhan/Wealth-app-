/*
 * screen-runtime.js — renders one prototype screen.
 *
 * Each screen page holds:
 *   <template id="screen-template">  markup with {{ holes }}, <sc-for> and <sc-if>
 *   a `Component` class (extends DCLogic) whose renderVals() returns the values for the holes
 *
 * Supported: {{ path.to.value }} in text and attributes, <sc-for list as>, <sc-if value>,
 * onClick / onChange / on… handlers, ref callbacks, setState, componentDidMount and
 * componentWillUnmount. Re-renders patch the page in place, so typing in an input keeps focus.
 */
(function () {
  'use strict';

  var BOOL_ATTRS = { disabled: 1, checked: 1, selected: 1, hidden: 1, readonly: 1, required: 1, open: 1, multiple: 1, autofocus: 1 };
  var HOLE = /\{\{\s*([^}]*?)\s*\}\}/g;
  var WHOLE = /^\s*\{\{\s*([^}]*?)\s*\}\}\s*$/;

  function DCLogic(props) {
    this.props = props || {};
    this.state = {};
  }
  DCLogic.prototype.renderVals = function () { return {}; };
  DCLogic.prototype.setState = function (update, cb) {
    var patch = typeof update === 'function' ? update(this.state, this.props) : update;
    this.state = Object.assign({}, this.state, patch || {});
    if (this.__screen) this.__screen.schedule(cb);
  };
  DCLogic.prototype.forceUpdate = function (cb) {
    if (this.__screen) this.__screen.schedule(cb);
  };

  function resolve(expr, scope) {
    expr = String(expr).trim();
    if (expr === 'true') return true;
    if (expr === 'false') return false;
    if (expr === 'null') return null;
    if (expr === 'undefined' || expr === '') return undefined;
    if (/^-?\d+(\.\d+)?$/.test(expr)) return Number(expr);
    if (/^'[^']*'$|^"[^"]*"$/.test(expr)) return expr.slice(1, -1);
    var parts = expr.split('.');
    var cur = scope;
    for (var i = 0; i < parts.length; i++) {
      if (cur == null) return undefined;
      cur = cur[parts[i]];
    }
    return cur;
  }

  function text(v) {
    return v == null || v === false ? '' : String(v);
  }

  function eventFor(attrName, el) {
    var type = attrName.slice(2).toLowerCase();
    if (type === 'change') {
      var tag = el.tagName.toLowerCase();
      var inputType = (el.getAttribute('type') || 'text').toLowerCase();
      var usesChange = tag === 'select' || (tag === 'input' && /^(checkbox|radio|file)$/.test(inputType));
      return usesChange ? 'change' : 'input';
    }
    if (type === 'doubleclick') return 'dblclick';
    if (type === 'focus') return 'focusin';
    if (type === 'blur') return 'focusout';
    return type;
  }

  function Screen(Component, props, root, template) {
    this.root = root;
    this.template = template;
    this.handlers = {};
    this.pending = false;
    this.callbacks = [];
    this.events = {};
    var inst = new Component(props);
    inst.props = props;
    if (!inst.state) inst.state = {};
    inst.__screen = this;
    this.inst = inst;
  }

  Screen.prototype.schedule = function (cb) {
    var self = this;
    if (cb) this.callbacks.push(cb);
    if (this.pending) return;
    this.pending = true;
    Promise.resolve().then(function () {
      self.pending = false;
      self.render();
      var cbs = self.callbacks.splice(0);
      cbs.forEach(function (fn) { try { fn(); } catch (e) { console.error(e); } });
    });
  };

  Screen.prototype.listen = function (type) {
    if (this.events[type]) return;
    this.events[type] = true;
    var self = this;
    var attr = 'data-on-' + type;
    this.root.addEventListener(type, function (e) {
      var el = e.target && e.target.nodeType === 1 ? e.target : e.target && e.target.parentElement;
      while (el && el !== self.root.parentNode) {
        var id = el.getAttribute && el.getAttribute(attr);
        if (id && self.handlers[id]) {
          try { self.handlers[id].call(null, e); } catch (err) { console.error(err); }
        }
        el = el.parentElement;
      }
    });
  };

  Screen.prototype.build = function (node, scope, out, ctx) {
    var self = this;
    if (node.nodeType === 3) {
      var value = node.nodeValue;
      out.push(document.createTextNode(value.indexOf('{{') < 0 ? value : value.replace(HOLE, function (_, e) { return text(resolve(e, scope)); })));
      return;
    }
    if (node.nodeType !== 1) return;
    var tag = node.localName;

    if (tag === 'sc-for') {
      var list = resolve((node.getAttribute('list') || '').replace(WHOLE, '$1'), scope);
      var as = node.getAttribute('as') || 'item';
      if (list && typeof list.length === 'number') {
        for (var i = 0; i < list.length; i++) {
          var inner = Object.create(scope);
          inner[as] = list[i];
          inner[as + 'Index'] = i;
          for (var c = node.firstChild; c; c = c.nextSibling) self.build(c, inner, out, ctx);
        }
      }
      return;
    }
    if (tag === 'sc-if') {
      var cond = resolve((node.getAttribute('value') || '').replace(WHOLE, '$1'), scope);
      if (cond) for (var k = node.firstChild; k; k = k.nextSibling) self.build(k, scope, out, ctx);
      return;
    }

    var el = node.cloneNode(false);
    var attrs = Array.prototype.slice.call(el.attributes);
    attrs.forEach(function (a) {
      var name = a.name;
      if (name.indexOf('hint-') === 0) { el.removeAttribute(name); return; }
      if (a.value.indexOf('{{') < 0) return;
      var whole = a.value.match(WHOLE);
      if (whole) {
        var v = resolve(whole[1], scope);
        if (name === 'ref') {
          el.removeAttribute(name);
          if (typeof v === 'function') {
            var rid = 'r' + (ctx.ref++);
            el.setAttribute('data-dc-ref', rid);
            ctx.refs.push([rid, v]);
          }
          return;
        }
        if (/^on[a-z]/.test(name)) {
          el.removeAttribute(name);
          if (typeof v === 'function') {
            var type = eventFor(name, el);
            var hid = 'h' + (ctx.handler++);
            ctx.handlers[hid] = v;
            el.setAttribute('data-on-' + type, hid);
            self.listen(type);
          }
          return;
        }
        if (v == null || v === false) {
          if (v === false && (name.indexOf('aria-') === 0 || name.indexOf('data-') === 0)) el.setAttribute(name, 'false');
          else el.removeAttribute(name);
        } else if (v === true) {
          el.setAttribute(name, BOOL_ATTRS[name] ? '' : 'true');
        } else {
          el.setAttribute(name, String(v));
        }
      } else {
        el.setAttribute(name, a.value.replace(HOLE, function (_, e) { return text(resolve(e, scope)); }));
      }
    });
    if (node.hasAttribute('value')) el.__value = el.getAttribute('value') || '';
    if (node.hasAttribute('checked')) el.__checked = el.hasAttribute('checked');

    var kids = [];
    for (var ch = node.firstChild; ch; ch = ch.nextSibling) self.build(ch, scope, kids, ctx);
    kids.forEach(function (n) { el.appendChild(n); });
    out.push(el);
  };

  function syncProps(el, from) {
    if (from.__value !== undefined && el.value !== from.__value) el.value = from.__value;
    if (from.__checked !== undefined) el.checked = from.__checked;
    el.__value = from.__value;
    el.__checked = from.__checked;
  }

  function sameNode(a, b) {
    return a.nodeType === b.nodeType && a.nodeName === b.nodeName && a.namespaceURI === b.namespaceURI;
  }

  function morphNode(f, t) {
    if (f.nodeType === 3) {
      if (f.nodeValue !== t.nodeValue) f.nodeValue = t.nodeValue;
      return;
    }
    var i, a;
    for (i = f.attributes.length - 1; i >= 0; i--) {
      a = f.attributes[i];
      if (!t.hasAttributeNS(a.namespaceURI, a.localName)) f.removeAttributeNS(a.namespaceURI, a.localName);
    }
    for (i = 0; i < t.attributes.length; i++) {
      a = t.attributes[i];
      if (f.getAttributeNS(a.namespaceURI, a.localName) !== a.value) f.setAttributeNS(a.namespaceURI, a.name, a.value);
    }
    syncProps(f, t);
    morphChildren(f, t);
  }

  function morphChildren(from, to) {
    var f = from.firstChild;
    var t = to.firstChild;
    while (t) {
      var tNext = t.nextSibling;
      if (!f) {
        from.appendChild(t);
      } else if (sameNode(f, t)) {
        morphNode(f, t);
        f = f.nextSibling;
      } else {
        var fNext = f.nextSibling;
        from.replaceChild(t, f);
        f = fNext;
      }
      t = tNext;
    }
    while (f) {
      var n = f.nextSibling;
      from.removeChild(f);
      f = n;
    }
  }

  Screen.prototype.render = function () {
    var vals = this.inst.renderVals() || {};
    var ctx = { handlers: {}, refs: [], handler: 0, ref: 0 };
    var nodes = [];
    var content = this.template.content;
    for (var c = content.firstChild; c; c = c.nextSibling) this.build(c, vals, nodes, ctx);
    this.handlers = ctx.handlers;
    if (!this.mounted) {
      var frag = document.createDocumentFragment();
      nodes.forEach(function (n) { frag.appendChild(n); });
      this.root.appendChild(frag);
      this.root.querySelectorAll('input, textarea, select').forEach(function (el) { syncProps(el, el); });
    } else {
      var holder = document.createElement('div');
      nodes.forEach(function (n) { holder.appendChild(n); });
      morphChildren(this.root, holder);
    }
    var root = this.root;
    ctx.refs.forEach(function (r) {
      var el = root.querySelector('[data-dc-ref="' + r[0] + '"]');
      try { r[1](el); } catch (e) { console.error(e); }
    });
  };

  Screen.prototype.mount = function () {
    this.render();
    this.mounted = true;
    var inst = this.inst;
    if (typeof inst.componentDidMount === 'function') {
      try { inst.componentDidMount(); } catch (e) { console.error(e); }
    }
    window.addEventListener('pagehide', function () {
      if (typeof inst.componentWillUnmount === 'function') {
        try { inst.componentWillUnmount(); } catch (e) { console.error(e); }
      }
    });
  };

  function fitToViewport(root, width) {
    function fit() {
      var avail = document.documentElement.clientWidth;
      // On a phone the screen fills the width exactly (no strips at the sides); on a larger window it stays phone-sized.
      root.style.zoom = (avail < width || avail <= 480) ? String(avail / width) : '';
    }
    fit();
    window.addEventListener('resize', fit);
  }

  /*
   * Journey stage. The design has separate screens for the same place at different moments
   * (first visit, plan ready but not started, plan started). The prototype remembers the stage on
   * this device and sends shared links (Portfolio, Net worth, Goals) to the screen that matches it.
   */
  var STAGE_KEY = 'pocketful-proto-stage';
  var ROUTES = {
    'new': {
      'Home.dc.html': 'HomeStart.dc.html', 'HomeReady.dc.html': 'HomeStart.dc.html',
      'Goals.dc.html': 'PersonaGate.dc.html', 'GoalDetail.dc.html': 'PersonaGate.dc.html',
      'PortfolioCheck.dc.html': 'PersonaGate.dc.html', 'Explore.dc.html': 'ExploreStart.dc.html'
    },
    'planned': {
      'Home.dc.html': 'HomeReady.dc.html', 'HomeStart.dc.html': 'HomeReady.dc.html',
      'Goals.dc.html': 'GoalApprove.dc.html', 'GoalDetail.dc.html': 'GoalApprove.dc.html',
      'PersonaGate.dc.html': 'GoalApprove.dc.html', 'ExploreStart.dc.html': 'Explore.dc.html'
    },
    'started': {
      'HomeStart.dc.html': 'Home.dc.html', 'HomeReady.dc.html': 'Home.dc.html', 'PersonaGate.dc.html': 'Goals.dc.html', 'ExploreStart.dc.html': 'Explore.dc.html'
    }
  };
  var OLD_NAMES = { 'sent': 'planned', 'approved': 'started' };
  // Seeing the plan makes it 'planned', but never undoes a plan that has started.
  var SETS = { 'Main.dc.html': 'new', 'GoalApprove.dc.html': 'planned', 'PlanApproval.dc.html': 'planned', 'PlanApproved.dc.html': 'planned', 'BeforeStart.dc.html': 'planned', 'GoalStatus.dc.html': 'started' };
  var RANK = { 'new': 0, 'planned': 1, 'started': 2 };

  function getStage() {
    var s = null;
    try { s = localStorage.getItem(STAGE_KEY); } catch (e) {}
    return OLD_NAMES[s] || s;
  }
  function setStage(s) { try { if (s) localStorage.setItem(STAGE_KEY, s); else localStorage.removeItem(STAGE_KEY); } catch (e) {} }

  function cameFromScreen() {
    var ref = document.referrer || '';
    if (!ref || history.length < 2) return false;
    try {
      var u = new URL(ref);
      return u.origin === location.origin && /\.dc\.html$/.test(u.pathname) && u.pathname !== location.pathname;
    } catch (e) { return false; }
  }

  function initStage() {
    var page = (location.pathname.split('/').pop() || '').split('?')[0];
    var asked = new URLSearchParams(location.search).get('stage');
    if (asked) setStage(asked === 'reset' ? null : (OLD_NAMES[asked] || asked));
    var sets = SETS[page];
    if (sets && (page === 'Main.dc.html' || (RANK[sets] || 0) >= (RANK[getStage()] || 0))) setStage(sets);
    if (page === 'HomeStart.dc.html' && !getStage()) setStage('new');
    document.addEventListener('click', function (e) {
      var a = e.target && e.target.closest ? e.target.closest('#screen-root a[href], .proto-tabs a[href]') : null;
      if (!a) return;
      var href = a.getAttribute('href');
      // A back button returns to the screen you came from, like the app's back would.
      // Opened straight from the screen list, it goes to the screen it names instead.
      if (/^Back/.test(a.getAttribute('aria-label') || '') && cameFromScreen()) {
        e.preventDefault();
        history.back();
        return;
      }
      var map = ROUTES[getStage()];
      if (map && map[href]) {
        e.preventDefault();
        location.href = map[href];
      }
    }, true);
  }

  window.DCLogic = DCLogic;
  window.DCScreen = {
    mount: function (Component, props) {
      var root = document.getElementById('screen-root');
      var template = document.getElementById('screen-template');
      initStage();
      var screen = new Screen(Component, props || {}, root, template);
      screen.mount();
      fitToViewport(root, parseInt(root.getAttribute('data-width') || '390', 10));
      return screen;
    }
  };
})();
