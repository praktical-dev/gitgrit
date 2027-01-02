const GAP = 16;

// The tour's card: a step's text and its buttons, beside an element or docked in the corner.
export class TourCard {
  constructor(root, actions) {
    this.actions = actions;
    this.element = document.createElement('section');
    this.element.className = 'gg-tour-card';
    this.element.tabIndex = -1;
    this.element.setAttribute('role', 'region');
    this.element.setAttribute('aria-label', 'Guided tour');
    this.element.setAttribute('aria-live', 'polite');
    this.element.hidden = true;
    root.append(this.element);
  }

  // `buttons`: [{ text, action, primary }]. `over`: nothing is left to end, `gone`: nor to hide.
  // `question`: a TourQuestion. `body` is GitGrit's own HTML (app.presentation.tours).
  show({ progress, title, body, hint, buttons, over, gone, question }) {
    const top = this._div('gg-tour-top');
    top.append(progress);
    if (!gone) top.append(this._button({ text: 'Hide', action: 'hide' }));
    const heading = document.createElement('h2');
    heading.textContent = title;
    const text = document.createElement('div');
    text.innerHTML = body;
    const actions = this._div('gg-tour-actions');
    if (!over && !gone) {
      const end = this._button({ text: 'End tour', action: 'end' });
      end.classList.add('gg-tour-end');
      actions.append(end);
    }
    actions.append(...buttons.map((button) => this._button(button)));
    this.element.replaceChildren(top, heading, text);
    if (hint) {
      const line = this._div('gg-tour-hint');
      line.textContent = hint;
      this.element.append(line);
    }
    if (question) this.element.append(question.element);
    this.element.append(actions);
    this.element.hidden = false;
  }

  hide() {
    this.element.hidden = true;
    this._keepRoom();
  }

  focus() {
    this.element.focus({ preventScroll: true });
  }

  dock() {
    this.element.dataset.docked = '';
    this.element.style.top = this.element.style.left = '';
    this._keepRoom();
  }

  // On a phone the card covers the bottom of the page: room under the page lets its end scroll clear of it.
  _keepRoom() {
    const height = this.element.offsetHeight;
    document.documentElement.style.setProperty('--gg-tour-room', height ? `${height + GAP}px` : '0');
  }

  // Below the element, else right, left or above it (above often hides the page's title); docked when it fits nowhere.
  placeBeside(box) {
    const { offsetWidth: width, offsetHeight: height } = this.element;
    const room = { width: document.documentElement.clientWidth, height: window.innerHeight };
    const along = (start, size, limit) => Math.max(GAP, Math.min(start, limit - size - GAP));
    let top;
    let left;
    if (window.matchMedia('(max-width: 639px)').matches) return this.dock();
    if (box.bottom + GAP + height <= room.height) {
      [top, left] = [box.bottom + GAP, along(box.left, width, room.width)];
    } else if (box.right + GAP + width <= room.width) {
      [top, left] = [along(box.top, height, room.height), box.right + GAP];
    } else if (box.left - GAP - width >= 0) {
      [top, left] = [along(box.top, height, room.height), box.left - GAP - width];
    } else if (box.top - GAP - height >= 0) {
      [top, left] = [box.top - GAP - height, along(box.left, width, room.width)];
    } else {
      return this.dock();
    }
    delete this.element.dataset.docked;
    this.element.style.top = `${top}px`;
    this.element.style.left = `${left}px`;
  }

  _button({ text, action, primary }) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = `btn btn-sm ${primary ? 'btn-primary' : 'btn-ghost'}`;
    button.textContent = text;
    button.dataset.tourAction = action;
    button.addEventListener('click', () => this.actions[action]());
    return button;
  }

  _div(className) {
    const div = document.createElement('div');
    div.className = className;
    return div;
  }
}
