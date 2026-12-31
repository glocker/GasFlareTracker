import { debounce } from "#app/debounce.js";

/**
 * Reusable date filter
 * No MapLibre/IControl dependency, so it can be mounted
 * anywhere - a map corner control or a plain overlay
 */
export class PeriodFilter {
  /** @type {HTMLInputElement} */
  input;
  #pending = false;

  /**
   * @param {(currentDate: string | undefined) => void} handlerCallback - called
   * with selected date (or undefined if cleared), debounced
   */
  constructor(handlerCallback) {
    this.input = document.createElement("input");
    this.input.setAttribute("type", "date");

    // Wrap once here, not per-event - debounce needs one shared timer across calls
    const debouncedHandler = debounce((date) => {
      this.#pending = false;
      handlerCallback(date);
    }, 1000);
    this.input.addEventListener("change", () => {
      this.#pending = true;
      debouncedHandler(this.input.value || undefined);
    });
  }

  /**
   * Sets displayed date without triggering change handler
   * @param {string} currentDate - ISO date to display
   */
  setValue(currentDate) {
    // A previous response can arrive before the new selection is sent.
    if (!this.#pending) this.input.value = currentDate;
  }
}
