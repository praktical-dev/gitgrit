// The role menus (components/role_picker.html) and the table comparing every
// role (components/role_comparison.html). Listens on the document, so a menu
// swapped in by HTMX works too. Picking a role changes the hidden field and
// fires "change" on it, as a <select> would.
(function () {
  var MARGIN = 8, GAP = 4;

  function buttonOf(menu) {
    return document.querySelector('[popovertarget="' + menu.id + '"]');
  }

  function options(menu) {
    return Array.from(menu.querySelectorAll('[role^="menuitem"]:not(:disabled)'));
  }

  function place(menu) {
    var at = buttonOf(menu).getBoundingClientRect();
    var size = menu.getBoundingClientRect();
    var below = at.bottom + GAP;
    var fits = below + size.height + MARGIN <= window.innerHeight;
    menu.style.left = Math.max(MARGIN, Math.min(at.left, window.innerWidth - size.width - MARGIN)) + 'px';
    menu.style.top = (fits ? below : Math.max(MARGIN, Math.min(
      at.top - size.height - GAP, window.innerHeight - size.height - MARGIN))) + 'px';
  }

  // Shows `role` as the picked one, without telling the form.
  function show(picker, role) {
    var shown = picker.querySelector('[data-role-option="' + role + '"]');
    picker.querySelector('input[name="role"]').value = role;
    picker.querySelectorAll('[data-role-option]').forEach(function (option) {
      option.setAttribute('aria-checked', String(option === shown));
    });
    var button = picker.querySelector('[data-role-button]');
    button.textContent = shown.dataset.roleLabel;
    button.setAttribute('aria-label', picker.dataset.label + ': ' + shown.dataset.roleLabel);
    var scope = picker.closest('[data-role-scope]');
    var summary = scope && scope.querySelector('[data-role-summary]');
    if (summary) summary.textContent = RoleGuide.of(role).label + ': ' + RoleGuide.of(role).summary;
  }

  window.RoleGuide = {
    of: function (role) {
      return JSON.parse(document.getElementById('role-guide').textContent)[role];
    },
    show: show,
  };

  // It can only be measured once open, so it stays invisible until placed (role_picker.css).
  document.addEventListener('toggle', function (event) {
    var menu = event.target;
    if (!menu.classList || !menu.classList.contains('gg-role-menu')) return;
    var open = event.newState === 'open';
    if (open) place(menu);
    menu.toggleAttribute('data-placed', open);
    if (open) (menu.querySelector('[aria-checked="true"]') || options(menu)[0]).focus({ preventScroll: true });
  }, true);

  // A menu is fixed to the window: when the page moves under it, it closes.
  document.addEventListener('scroll', function (event) {
    var menu = document.querySelector('.gg-role-menu:popover-open');
    if (menu && !menu.contains(event.target)) menu.hidePopover();
  }, true);

  document.addEventListener('click', function (event) {
    var option = event.target.closest('[data-role-option]');
    if (option) {
      var picker = option.closest('[data-role-picker]');
      var field = picker.querySelector('input[name="role"]');
      var changed = field.value !== option.dataset.roleOption;
      option.closest('.gg-role-menu').hidePopover();
      if (!changed) return;
      show(picker, option.dataset.roleOption);
      field.dispatchEvent(new Event('change', { bubbles: true }));
      return;
    }
    if (event.target.closest('[data-compare-roles]')) {
      var menu = event.target.closest('.gg-role-menu');
      if (menu) menu.hidePopover();
      document.getElementById('roles-dialog').showModal();
    }
  });

  document.addEventListener('keydown', function (event) {
    var menu = event.target.closest && event.target.closest('.gg-role-menu');
    if (!menu) return;
    var all = options(menu);
    var at = all.indexOf(document.activeElement);
    var to = {
      ArrowDown: (at + 1) % all.length,
      ArrowUp: (at - 1 + all.length) % all.length,
      Home: 0,
      End: all.length - 1,
    }[event.key];
    if (event.key === 'Tab') menu.hidePopover();
    if (to === undefined) return;
    event.preventDefault();
    all[to].focus();
  });
})();
