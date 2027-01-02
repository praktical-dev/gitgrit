import { TourCard } from './tour_card.js';
import { TourLight } from './tour_light.js';

const HIDDEN_KEY = 'gg-tour-hidden';

// The guided tour on one page. The server says which step the member is on and what it says here
// (app.presentation.tours.TourGuide); this shows its tooltips one after another, follows the page as
// it changes, and asks the server again whenever something was done that may have moved the tour on.
export class GuidedTour {
  constructor(root, tour) {
    this.root = root;
    this.tour = tour;
    this.passedSpots = 0;
    this.light = new TourLight(root);
    this.card = new TourCard(root, {
      next: () => this.nextSpot(),
      moveOn: () => this.moveOn(),
      hide: () => this.setHidden(true),
      end: () => this.end(),
    });
    this.pill = this._pill();
  }

  start() {
    this.draw();
    const redraw = () => this._soon();
    window.addEventListener('scroll', redraw, { passive: true, capture: true });
    window.addEventListener('resize', redraw);
    document.addEventListener('change', redraw);
    document.addEventListener('transitionend', redraw);
    // A menu opens when its button has the focus, and closes without it.
    document.addEventListener('focusin', redraw);
    document.addEventListener('focusout', redraw);
    // Ignore what the tour itself changes, or it would answer its own redraws forever.
    new MutationObserver((changes) => {
      if (changes.some((change) => !this.root.contains(change.target))) redraw();
    }).observe(document.body, {
      subtree: true, childList: true, attributes: true, attributeFilter: ['class', 'style', 'open', 'hidden'],
    });
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && this.root.contains(document.activeElement)) this.setHidden(true);
    });
    document.addEventListener('htmx:afterRequest', (event) => {
      if (event.detail.requestConfig?.verb !== 'get') this.refresh();
    });
    // Back from another tab or a terminal, where a step may have been done.
    document.addEventListener('visibilitychange', () => { if (!document.hidden) this.refresh(); });
    window.addEventListener('focus', () => this.refresh());
  }

  get hidden() {
    return sessionStorage.getItem(HIDDEN_KEY) === this.tour.step;
  }

  // Hidden until the tour reaches another step.
  setHidden(hidden) {
    if (hidden) sessionStorage.setItem(HIDDEN_KEY, this.tour.step);
    else sessionStorage.removeItem(HIDDEN_KEY);
    this.draw();
    (hidden ? this.pill : this.card).focus();
  }

  draw() {
    this.shown = null;
    const visible = this.tour && !this.hidden;
    this.pill.hidden = !this.tour || visible;
    if (visible) return this._update();
    this.card.hide();
    this.light.off();
    if (this.tour) this.pill.textContent = `Tour: ${this.tour.number} of ${this.tour.total}`;
  }

  nextSpot() {
    this.passedSpots = this.shown.index + 1;
    this._update();
    this.card.focus();
  }

  async moveOn() {
    const tour = await this._ask(this.root.dataset.moveOnUrl, { step: this.tour.step });
    if (tour === undefined) return;
    this._arrive(tour);
    if (tour) this.card.focus();
  }

  async end() {
    const tour = await this._ask(this.root.dataset.endUrl, {});
    if (tour !== undefined) this._arrive(tour);
  }

  async refresh() {
    if (!this.tour) return;
    const url = `${this.root.dataset.stateUrl}?page=${encodeURIComponent(this.root.dataset.page)}`;
    const response = await fetch(url, { headers: { Accept: 'application/json' } }).catch(() => null);
    if (!response?.ok || response.redirected) return;
    const { tour } = await response.json();
    if (tour?.step !== this.tour?.step) this._arrive(tour);
  }

  _arrive(tour) {
    this.tour = tour;
    this.passedSpots = 0;
    this.draw();
  }

  // The answer's tour, or undefined when the server could not be asked.
  async _ask(url, values) {
    const response = await fetch(url, {
      method: 'POST',
      headers: { 'X-CSRFToken': this.root.dataset.csrf },
      body: new URLSearchParams({ page: this.root.dataset.page, ...values }),
    }).catch(() => null);
    return response?.ok && !response.redirected ? (await response.json()).tour : undefined;
  }

  // The first tooltip not moved past whose element can be seen.
  _spot() {
    const spots = this.tour.spots;
    for (let index = this.passedSpots; index < spots.length; index += 1) {
      const { anchor, until } = spots[index];
      if (until && document.querySelector(until)) continue;
      const element = this._seen(anchor);
      if (element) return { index, element, ...spots[index] };
    }
    return null;
  }

  // The next click on the way to the step: the furthest one that can be seen, so an opened menu's
  // link comes before the menu's button.
  _click() {
    const { clicks } = this.tour.way;
    for (let index = clicks.length - 1; index >= 0; index -= 1) {
      const element = this._seen(clicks[index].anchor);
      if (element) return { index: `click-${index}`, element, say: clicks[index].say };
    }
    return null;
  }

  // The anchor's selectors are in order of preference, unlike a selector list, which finds the first on the page.
  _seen(anchor) {
    for (const selector of anchor.split(', ')) {
      const element = [...document.querySelectorAll(selector)].find((found) => (
        found.checkVisibility({ visibilityProperty: true }) && found.getBoundingClientRect().width
      ));
      if (element) return element;
    }
    return null;
  }

  _update() {
    if (!this.tour || this.hidden) return;
    const spot = this._spot() || this._click();
    const key = spot ? spot.index : 'lost';
    if (this.shown?.key !== key || this.shown.element !== spot?.element) {
      const moved = this.shown?.key !== key;
      this.shown = { key, index: spot?.index, element: spot?.element };
      if (moved) this.card.show(!spot || spot.say ? this._signpost(spot) : this._tooltip(spot));
      if (spot) this._bringIntoView(spot.element);
      // Once more when the page has settled: a section that is still opening moves its element.
      const shown = this.shown;
      setTimeout(() => { if (spot && this.shown === shown) this._bringIntoView(spot.element); }, 600);
    }
    if (!spot) {
      this.light.off();
      this.card.dock();
      return;
    }
    const box = spot.element.getBoundingClientRect();
    this.light.on(box, Boolean(spot.say));
    this.card.placeBeside(box);
  }

  _tooltip({ index, title, body, until }) {
    const more = index < this.tour.spots.length - 1;
    const buttons = [];
    let hint = '';
    if (more && !until) {
      buttons.push({ text: 'Next', action: 'next', primary: true });
    } else if (more && !this.tour.asks) {
      buttons.push({ text: 'Skip', action: 'moveOn' });
    } else if (!this.tour.asks) {
      buttons.push({ text: this.tour.last ? 'Finish' : 'Next', action: 'moveOn', primary: true });
    } else {
      hint = more ? '' : 'The tour moves on when this is done.';
    }
    if (this.tour.asks && !this.tour.putOff) buttons.unshift({ text: 'Do this later', action: 'moveOn' });
    return { progress: this._progress(index), title, body, hint, buttons, over: this.tour.last };
  }

  // On a page the step does not happen on: what to click to get there.
  _signpost(click) {
    const { title, body, clicks } = this.tour.way;
    const say = (click || clicks[0]).say;
    const buttons = [];
    if (!this.tour.asks) buttons.push({ text: this.tour.last ? 'Finish' : 'Skip', action: 'moveOn' });
    else if (!this.tour.putOff) buttons.push({ text: 'Do this later', action: 'moveOn' });
    return {
      progress: this._progress(),
      title,
      body: `<p>${body}</p><p class="gg-tour-say">${say}</p>`,
      buttons,
      over: this.tour.last,
    };
  }

  _progress(index) {
    const { number, total, spots } = this.tour;
    const part = index !== undefined && spots.length > 1 ? ` · ${index + 1}/${spots.length}` : '';
    return `Step ${number} of ${total}${part}`;
  }

  _bringIntoView(element) {
    const box = element.getBoundingClientRect();
    const phone = window.matchMedia('(max-width: 639px)').matches;
    const bottom = phone ? window.innerHeight * 0.5 : window.innerHeight - 40;
    if (box.top >= 72 && box.bottom <= bottom) return;
    if (element.closest('.navbar')) return;
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const tall = phone || box.height > window.innerHeight * 0.6;
    const top = tall ? box.top - 88 : box.top - (window.innerHeight - box.height) / 2;
    window.scrollBy({ top, behavior: calm ? 'auto' : 'smooth' });
  }

  _soon() {
    if (this.waiting) return;
    this.waiting = true;
    requestAnimationFrame(() => {
      this.waiting = false;
      this._update();
    });
  }

  _pill() {
    const pill = document.createElement('button');
    pill.type = 'button';
    pill.className = 'gg-tour-pill btn btn-sm btn-primary shadow-lg';
    pill.hidden = true;
    pill.addEventListener('click', () => this.setHidden(false));
    this.root.append(pill);
    return pill;
  }
}
