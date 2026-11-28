/** @jest-environment jsdom */
// SEC-4: the access token must not sit in localStorage; the HttpOnly cookie carries the session.
import { apiService } from '../src/ts/services/api-service';
import { authService } from '../src/ts/services/auth-service';

const user = { id: 1, username: 'admin', email: 'a@example.test', role: 'admin' };

describe('SEC-4 token storage', () => {
    beforeEach(() => {
        jest.useFakeTimers();
        localStorage.clear();
        sessionStorage.clear();
    });

    afterEach(async () => {
        jest.restoreAllMocks();
        jest.useRealTimers();
    });

    it('login keeps no access token in browser storage', async () => {
        jest.spyOn(apiService, 'post').mockResolvedValue({ data: { access_token: 'secret-token' } } as any);
        jest.spyOn(apiService, 'get').mockResolvedValue({ data: user } as any);

        const result = await authService.login({ username: 'admin', password: 'x' } as any);

        expect(result.error).toBeUndefined();
        const stored = JSON.stringify({ ...localStorage }) + JSON.stringify({ ...sessionStorage });
        expect(stored).not.toContain('secret-token');
        expect(localStorage.getItem('access_token')).toBeNull();
        expect(localStorage.getItem('auth_token')).toBeNull();
        await authService.logout();
    });

    it('removes a token that an older version saved in localStorage', async () => {
        localStorage.setItem('access_token', 'old-token');
        localStorage.setItem('auth_token', 'old-chat-token');
        sessionStorage.setItem('auth_token', 'old-session-token');

        await authService.initialize();

        expect(localStorage.getItem('access_token')).toBeNull();
        expect(localStorage.getItem('auth_token')).toBeNull();
        expect(sessionStorage.getItem('auth_token')).toBeNull();
    });

    it('api requests send the session cookie and no Authorization header', async () => {
        localStorage.setItem('access_token', 'old-token');       // even a leftover token is never used
        const fetchMock = jest.fn().mockResolvedValue({
            ok: true, status: 200, headers: { get: () => 'application/json' }, json: async () => ({})
        });
        const original = global.fetch;
        global.fetch = fetchMock as any;
        try {
            await apiService.get('/students/');
        } finally {
            global.fetch = original;
        }
        const options = fetchMock.mock.calls[0][1];
        expect(options.credentials).toBe('include');
        expect((options.headers as Headers).get('Authorization')).toBeNull();
    });
});
