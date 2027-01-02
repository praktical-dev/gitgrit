import { TourCard } from './tour_card.js';
import { TourClock } from './tour_clock.js';
import { TourLight } from './tour_light.js';
import { TourQuestion } from './tour_question.js';

const HIDDEN_KEY = 'gg-tour-hidden';

// The guided tour on one page. The server says which step the member is on and what it says here
// (app.presentation.tours.TourGuide); this shows its tooltips one after another, follows the page as
// it changes, and asks the server again whenever something was done that may have moved the tour on.
export class GuidedTour {
  constructor(root, tour) {
    this.root = root;
    this.tour = tour;
    this.passedSpots = 0;
    this.clock = new TourClock();
    this.light = new TourLight(root);
    this.card = new TourCard(root, {
      next: () => this.nextSpot(),
      moveOn: () => this.moveOn(),
      hide: () => this.setHidden(true),
      end: () => this.end(),
      send: () => this.sendReason(),
      close: () => this.close(),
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
      if (event.key !== 'Escape' || !this.root.contains(document.activeElement)) return;
      if (this.tour) this.setHidden(true);
      else this.close();
    });
    document.addEventListener('htmx:afterRequest', (event) => {
      if (event.detail.requestConfig?.verb !== 'get') this.refresh();
    });
    // Back from another tab or a terminal, where a step may have been done.
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) this._tellTime();
      else this.refresh();
    });
    window.addEventListener('focus', () => this.refresh());
    window.addEventListener('pagehide', () => this._tellTime());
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
    const opinion = this.tour.last ? this._rating().values : {};
    const answer = await this._ask(this.root.dataset.moveOnUrl, { step: this.tour.step, seconds: this.clock.read(), ...opinion });
    if (!answer) return;
    this._arrive(answer.tour);
    if (answer.tour) this.card.focus();
  }

  async end() {
    const answer = await this._ask(this.root.dataset.endUrl, { seconds: this.clock.read() });
    if (!answer) return;
    this._arrive(null);
    if (answer.ask) this._askWhy(answer.ask);
  }

  async sendReason() {
    const { run, question } = this.leaving;
    this.close();
    await this._ask(this.root.dataset.whyUrl, { run, ...question.values });
  }

  close() {
    this.card.hide();
  }

  async refresh() {
    if (!this.tour) return;
    const url = `${this.root.dataset.stateUrl}?page=${encodeURIComponent(this.root.dataset.page)}`;
    const response = await fetch(url, { headers: { Accept: 'application/json' } }).catch(() => null);
    if (!response?.ok || response.redirected) return;
    const { tour } = await response.json();
    if (tour?.step === this.tour?.step) return;
    this._tellTime();
    this._arrive(tour);
  }

  _arrive(tour) {
    this.tour = tour;
    this.passedSpots = 0;
    this.draw();
  }

  // How useful the tour was, asked on its last card.
  _rating() {
    this.rating ||= new TourQuestion({
      name: 'rating',
      question: 'How useful was this tour?',
      choices: [1, 2, 3, 4, 5].map((value) => ({ value, label: `${value}` })),
      ends: ['Not useful', 'Very useful'],
      comment: 'What would make it better?',
      commentLater: true,
    });
    return this.rating;
  }

  _askWhy({ run, reasons }) {
    const question = new TourQuestion({
      name: 'reason', question: 'What made you stop?', choices: reasons, comment: 'Anything else?',
    });
    this.leaving = { run, question };
    this.card.show({
      progress: 'Guided tour',
      title: 'Tour ended',
      body: 'You can take it again from your profile menu.',
      buttons: [{ text: 'Skip', action: 'close' }, { text: 'Send', action: 'send', primary: true }],
      gone: true,
      question,
    });
    this.card.dock();
    this.card.focus();
  }

  // For the statistics, when the page is left: the browser sends it even then.
  _tellTime() {
    const seconds = this.clock.read();
    if (!this.tour || seconds < 0.2) return;
    fetch(this.root.dataset.timeUrl, {
      method: 'POST',
      keepalive: true,
      headers: { 'X-CSRFToken': this.root.dataset.csrf },
      body: new URLSearchParams({ step: this.tour.step, seconds }),
    }).catch(() => {});
  }

  // The server's answer, or null when it could not be asked.
  async _ask(url, values) {
    const response = await fetch(url, {
      method: 'POST',
      headers: { 'X-CSRFToken': this.root.dataset.csrf },
      body: new URLSearchParams({ page: this.root.dataset.page, ...values }),
    }).catch(() => null);
    if (!response?.ok || response.redirected) return null;
    return response.status === 204 ? {} : response.json();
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
    const question = this.tour.last ? this._rating() : null;
    return { progress: this._progress(index), title, body, hint, buttons, over: this.tour.last, question };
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
