import { jest } from '@jest/globals';

const mockGetState = jest.fn();

jest.unstable_mockModule('@/ts/components/auth/auth-context', () => ({
    authContext: {
        getState: mockGetState
    }
}));

const { navigateToPage } = await import('../src/ts/router');

describe('Router authentication and navigation', () => {
    beforeEach(() => {
        jest.clearAllMocks();

        document.body.innerHTML = `
            <div id="toast-container"></div>
            <h1 id="page-title"></h1>
            <button class="menu-item" data-page="reports"></button>
            <button class="menu-item" data-page="settings"></button>
            <button class="menu-item" data-page="dashboard"></button>
            <section class="page" id="reports-page"></section>
            <section class="page" id="settings-page"></section>
            <section class="page" id="dashboard-page"></section>
        `;

        window.location.hash = '';
    });

    test('redirects unauthenticated users to login when opening a protected page', async () => {
        mockGetState.mockReturnValue({
            isAuthenticated: false,
            user: null
        });

        await navigateToPage('reports');

        expect(window.location.hash).toBe('#login');
        expect(document.querySelector('.toast-info')?.textContent)
            .toContain('Please log in to access this page');
    });

    test('allows authenticated users to open a protected page', async () => {
        mockGetState.mockReturnValue({
            isAuthenticated: true,
            user: { id: 1, username: 'staff' }
        });

        await navigateToPage('settings');

        expect(window.location.hash).toBe('#settings');
        expect(document.getElementById('page-title')?.textContent).toBe('Settings');
        expect(document.querySelector('[data-page="settings"]')?.classList.contains('active'))
            .toBe(true);
        expect(document.getElementById('settings-page')?.classList.contains('active'))
            .toBe(true);
    });

    test('redirects authenticated users away from the login page', async () => {
        mockGetState.mockReturnValue({
            isAuthenticated: true,
            user: { id: 1, username: 'staff' }
        });

        await navigateToPage('login');

        expect(window.location.hash).toBe('#dashboard');
        expect(document.getElementById('page-title')?.textContent).toBe('Dashboard');
    });
});
