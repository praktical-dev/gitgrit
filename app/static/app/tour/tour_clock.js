// How long the tour's step has been in view: it stands still while the tab is in the background.
export class TourClock {
  constructor() {
    this.gathered = 0;
    this.since = document.hidden ? null : performance.now();
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) this._stop();
      else this.since = performance.now();
    });
  }

  // The seconds since it was last read, which starts it over.
  read() {
    const running = this.since !== null;
    this._stop();
    const seconds = this.gathered / 1000;
    this.gathered = 0;
    if (running) this.since = performance.now();
    return seconds;
  }

  _stop() {
    if (this.since !== null) this.gathered += performance.now() - this.since;
    this.since = null;
  }
}
