import { escapeHtml } from '../../utils/escape';
// Loading Component for dynamic imports and async operations

/**
 * A reusable loading component that shows a spinner with optional message.
 * Used during dynamic imports and other async operations.
 */
export class LoadingComponent extends HTMLElement {
    private shadow: ShadowRoot;

    constructor(message: string = 'Loading...') {
        super();
        this.shadow = this.attachShadow({ mode: 'open' });

        const template = document.createElement('template');
        template.innerHTML = `
            <link rel="stylesheet" href="/styles/components/loading-component.css">
            <div class="loading-container">
                <icon-spinner class="spinner" size="24"></icon-spinner>
                <span class="message">${escapeHtml(message)}</span>
            </div>
        `;

        this.shadow.appendChild(template.content.cloneNode(true));
    }

    /**
     * Updates the loading message.
     */
    setMessage(message: string): void {
        const messageEl = this.shadow.querySelector('.message') as HTMLElement;
        if (messageEl) {
            messageEl.textContent = message;
        }
    }

    /**
     * Shows or hides the loading component.
     */
    setVisible(visible: boolean): void {
        this.classList.toggle('visible', visible);
    }

    /**
     * Removes the loading component from the DOM.
     */
    remove(): void {
        if (this.parentElement) {
            this.parentElement.removeChild(this);
        }
    }
}

// Register the custom element
customElements.define('loading-component', LoadingComponent);