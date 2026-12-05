import { describe, test, expect, beforeEach, jest } from '@jest/globals';

const mockGet = jest.fn<(endpoint: string) => Promise<any>>();

jest.unstable_mockModule('@/ts/services/api-service', () => ({
    apiService: { get: mockGet }
}));

const { loadRouteCards, ridersText } = await import('../../src/ts/page-managers/transport-routes');

// Rows like the ones the server sends. They exist only inside these tests.
const north = { route_id: 1, name: 'North Route', driver_id: 9, driver_name: 'Test Driver One',
                rider_count: 3, monthly_fee: 400, expected_monthly_total: 1200 };
const east = { route_id: 2, name: 'East Route', driver_id: null, driver_name: 'No driver assigned',
               rider_count: 1, monthly_fee: 450, expected_monthly_total: 450 };
const summary = { routes: [east, north], totals: { routes: 2, riders: 4, expected_monthly_total: 1650 } };
const northDetail = { route: north, riders: [
    { id: 1, name: 'Asha', admission_no: 'S-1', class_label: '5-A' },
    { id: 2, name: 'Gita', admission_no: null, class_label: 'No class' }] };

const root = () => document.getElementById('transport-routes-root')!;
const flush = () => new Promise(resolve => setTimeout(resolve, 0));

describe('Transport route cards (TRN-1)', () => {
    beforeEach(() => {
        document.body.innerHTML = '<div id="transport-routes-root"></div>';
        mockGet.mockReset();
    });

    test('ridersText says rider or riders', () => {
        expect(ridersText(1)).toBe('1 rider');
        expect(ridersText(0)).toBe('0 riders');
        expect(ridersText(3)).toBe('3 riders');
    });

    test('shows each route with driver, riders and rupees from the server, plus totals', async () => {
        mockGet.mockResolvedValue({ data: summary, status: 200 });
        await loadRouteCards();
        expect(mockGet).toHaveBeenCalledWith('/routes/summary');
        const text = root().textContent!;
        expect(text).toContain('North Route');
        expect(text).toContain('Test Driver One');
        expect(text).toContain('No driver assigned');
        expect(text).toContain('₹1,200');
        expect(text).toContain('₹1,650');
        expect(text).not.toContain('$');
        expect(root().querySelectorAll('tbody tr')).toHaveLength(2);
    });

    test('a route name from the server is shown as text and never becomes markup', async () => {
        const attack = '<img src=x onerror=alert(1)>';
        mockGet.mockResolvedValue({ data: { routes: [{ ...north, name: attack, driver_name: attack }],
                                            totals: { routes: 1, riders: 3, expected_monthly_total: 1200 } }, status: 200 });
        await loadRouteCards();
        expect(root().querySelector('img')).toBeNull();
        expect(root().textContent).toContain(attack);
    });

    test('pressing a route opens its riders: name, class and admission number only', async () => {
        mockGet.mockResolvedValueOnce({ data: summary, status: 200 })
               .mockResolvedValueOnce({ data: northDetail, status: 200 });
        await loadRouteCards();
        const button = [...root().querySelectorAll('button')].find(b => b.textContent === 'North Route')!;
        button.click();
        await flush();
        expect(mockGet).toHaveBeenLastCalledWith('/routes/1');
        const panel = document.getElementById('transport-riders')!;
        expect(panel.textContent).toContain('Riders on North Route');
        expect(panel.textContent).toContain('Asha');
        expect(panel.textContent).toContain('5-A');
        expect(panel.textContent).toContain('S-1');
        expect(panel.textContent).toContain('No class');
        expect(panel.textContent).toContain('–');            // Gita has no admission number
        expect([...panel.querySelectorAll('th')].map(th => th.textContent)).toEqual(['Name', 'Class', 'Admission no']);
    });

    test('Close hides the riders again', async () => {
        mockGet.mockResolvedValueOnce({ data: summary, status: 200 })
               .mockResolvedValueOnce({ data: northDetail, status: 200 });
        await loadRouteCards();
        [...root().querySelectorAll('button')].find(b => b.textContent === 'North Route')!.click();
        await flush();
        [...root().querySelectorAll('button')].find(b => b.textContent === 'Close')!.click();
        expect(document.getElementById('transport-riders')!.textContent).toBe('');
    });

    test('a route with no riders says so', async () => {
        mockGet.mockResolvedValueOnce({ data: summary, status: 200 })
               .mockResolvedValueOnce({ data: { route: { ...north, rider_count: 0, expected_monthly_total: 0 }, riders: [] }, status: 200 });
        await loadRouteCards();
        [...root().querySelectorAll('button')].find(b => b.textContent === 'North Route')!.click();
        await flush();
        expect(document.getElementById('transport-riders')!.textContent).toContain('No active riders on this route.');
    });

    test('no routes in the database shows a plain note, not zeros', async () => {
        mockGet.mockResolvedValue({ data: { routes: [], totals: { routes: 0, riders: 0, expected_monthly_total: 0 } }, status: 200 });
        await loadRouteCards();
        expect(root().textContent).toContain('No transport routes have been added yet.');
        expect(root().querySelector('table')).toBeNull();
    });

    test('a server error shows a note and does not throw', async () => {
        mockGet.mockResolvedValue({ error: 'HTTP 500', status: 500 });
        await expect(loadRouteCards()).resolves.toBeUndefined();
        expect(root().textContent).toContain('Could not load the routes');
    });

    test('a network failure with no status shows the same note', async () => {
        mockGet.mockResolvedValue({ error: 'Failed to fetch' });
        await loadRouteCards();
        expect(root().textContent).toContain('Could not load the routes');
    });

    test('a refused role (403) is told the page is for the office', async () => {
        mockGet.mockResolvedValue({ error: 'Forbidden', status: 403 });
        await loadRouteCards();
        expect(root().textContent).toContain('admin and the office clerk');
        expect(root().querySelector('table')).toBeNull();
    });

    test('a rider list that fails shows a note and keeps the route list', async () => {
        mockGet.mockResolvedValueOnce({ data: summary, status: 200 }).mockResolvedValueOnce({ error: 'HTTP 500', status: 500 });
        await loadRouteCards();
        [...root().querySelectorAll('button')].find(b => b.textContent === 'North Route')!.click();
        await flush();
        expect(document.getElementById('transport-riders')!.textContent).toContain('Could not load the riders');
        expect(root().querySelectorAll('tbody tr')).toHaveLength(2);
    });

    test('a slow answer for an earlier route never replaces the route picked last', async () => {
        let releaseNorth: (value: unknown) => void = () => {};
        mockGet.mockResolvedValueOnce({ data: summary, status: 200 })
               .mockReturnValueOnce(new Promise(resolve => { releaseNorth = resolve; }))
               .mockResolvedValueOnce({ data: { route: east, riders: [{ id: 5, name: 'Gita', admission_no: 'S-5', class_label: '4-B' }] }, status: 200 });
        await loadRouteCards();
        const find = (label: string) => [...root().querySelectorAll('button')].find(b => b.textContent === label)!;
        find('North Route').click();
        find('East Route').click();
        await flush();
        releaseNorth({ data: northDetail, status: 200 });
        await flush();
        const panel = document.getElementById('transport-riders')!;
        expect(panel.textContent).toContain('Riders on East Route');
        expect(panel.textContent).not.toContain('Asha');
    });

    test('does nothing when the page has no routes section', async () => {
        document.body.innerHTML = '';
        await expect(loadRouteCards()).resolves.toBeUndefined();
        expect(mockGet).not.toHaveBeenCalled();
    });
});
