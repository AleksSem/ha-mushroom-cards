import { CARD_VERSION } from './const';

console.info(
  `%c HA-CARDS %c v${CARD_VERSION} `,
  'color: white; background: #555; font-weight: bold; padding: 2px 6px; border-radius: 4px 0 0 4px;',
  'color: white; background: #1976d2; font-weight: bold; padding: 2px 6px; border-radius: 0 4px 4px 0;',
);

import './cards/air-purifier-card/air-purifier-card';
import './cards/light-card/light-card';
import './cards/plug-card/plug-card';
import './cards/plug-group-card/plug-group-card';
import './cards/timer-card/timer-card';

// Fallback: rebuild any error cards that HA's built-in whenDefined didn't catch.
// HA creates hui-error-card with a whenDefined+ll-rebuild listener, but it can
// fail silently in some environments (Android WebView, add_extra_js_url timing).
// We traverse shadow DOM to find remaining error cards and force ll-rebuild.
setTimeout(() => {
  const walk = (node: Document | ShadowRoot | Element): void => {
    if (node instanceof Element) {
      if (node.localName === 'hui-error-card') {
        node.dispatchEvent(new Event('ll-rebuild', { bubbles: true, composed: true }));
        return;
      }
      if (node.shadowRoot) walk(node.shadowRoot);
    }
    const children = (node as ParentNode).children;
    if (children) {
      for (let i = 0; i < children.length; i++) {
        walk(children[i]);
      }
    }
  };
  walk(document);
}, 500);
