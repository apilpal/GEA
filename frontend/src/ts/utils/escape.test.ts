/** @jest-environment jsdom */
import { escapeHtml } from './escape';
import { handleApiError, showErrorToast } from './error-handler';

describe('SEC-1 shared escapeHtml', () => {
    it('escapes the five HTML characters and handles empty values', () => {
        expect(escapeHtml(`<a href="x" onclick='y'>&</a>`)).toBe('&lt;a href=&quot;x&quot; onclick=&#39;y&#39;&gt;&amp;&lt;/a&gt;');
        expect(escapeHtml(null)).toBe('');
        expect(escapeHtml(undefined)).toBe('');
        expect(escapeHtml(0)).toBe('0');
    });
});

describe('SEC-1 toasts', () => {
    beforeEach(() => {
        document.body.innerHTML = '<div id="toast-container"></div>';
    });

    it('shows hostile text as plain text, with no element created', () => {
        showErrorToast('<img src=x onerror=alert(1)>');
        const toast = document.querySelector('#toast-container .toast')!;
        expect(toast.querySelector('img')).toBeNull();
        expect(toast.querySelector('span')!.textContent).toBe('<img src=x onerror=alert(1)>');
    });

    it('does not escape an API error message twice', () => {
        handleApiError(new Error('Fees & dues <5'), 'Load');
        expect(document.querySelector('#toast-container .toast span')!.textContent).toBe('Load: Fees & dues <5');
    });
});
