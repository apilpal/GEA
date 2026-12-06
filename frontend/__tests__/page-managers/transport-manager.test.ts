import { describe, test, expect, beforeEach, jest } from '@jest/globals';

const mockGet = jest.fn<(endpoint: string) => Promise<any>>();

jest.unstable_mockModule('@/ts/services/api-service', () => ({
    apiService: { get: mockGet }
}));

const { loadDriverStudents } = await import('../../src/ts/page-managers/transport-manager');

// Rows like the ones the server sends. They exist only inside these tests.
const north = { route_id: 1, name: 'North Route', driver_id: 9, driver_name: 'Test Driver One',
                rider_count: 2, monthly_fee: 400, expected_monthly_total: 800 };
const quiet = { route_id: 2, name: 'Quiet Route', driver_id: 10, driver_name: 'Test Driver Two',
                rider_count: 0, monthly_fee: 300, expected_monthly_total: 0 };
const summary = { routes: [north, quiet], totals: { routes: 2, riders: 2, expected_monthly_total: 800 } };
const northDetail = { route: north, riders: [
    { id: 1, name: 'Asha', admission_no: 'S-1', class_label: '5-A' },
    { id: 2, name: 'Gita', admission_no: null, class_label: 'No class' }] };
const driverInfo = { name: 'Test Driver One', route: 'North Route', status: 'active', total_students: 2 };

const body = () => document.getElementById('driver-table-body')!;
const cells = () => Array.from(body().querySelectorAll('tr')).map(row =>
    Array.from(row.querySelectorAll('td')).map(cell => cell.textContent));
let card: { setDriverInfo: jest.Mock };

/** Answers each endpoint the way the server would, unless a test says otherwise. */
function serve(overrides: Record<string, any> = {}) {
    const answers: Record<string, any> = {
        '/drivers/Test%20Driver%20One/info': { data: driverInfo, status: 200 },
        '/routes/summary': { data: summary, status: 200 },
        '/routes/1': { data: northDetail, status: 200 },
        ...overrides
    };
    mockGet.mockImplementation(async (endpoint: string) => answers[endpoint] ?? { error: 'not found', status: 404 });
}

describe('Transport page: driver card and Route Details come from the database', () => {
    beforeEach(() => {
        document.body.innerHTML = '<driver-info></driver-info><table><tbody id="driver-table-body"></tbody></table>';
        card = { setDriverInfo: jest.fn() };
        Object.assign(document.querySelector('driver-info') as any, card);
        mockGet.mockReset();
    });

    test('lists the riders of the route that has this driver', async () => {
        serve();
        await loadDriverStudents('Test Driver One');
        expect(cells()).toEqual([
            ['1', 'North Route', 'Asha', '5-A', 'S-1'],
            ['2', 'North Route', 'Gita', 'No class', '–']]);
    });

    test('the driver card gets the real driver record, not a name turned into a route', async () => {
        serve();
        await loadDriverStudents('Test Driver One');
        expect(card.setDriverInfo).toHaveBeenCalledWith(driverInfo);
    });

    test('never asks for the old CSV file endpoint', async () => {
        serve();
        await loadDriverStudents('Test Driver One');
        const asked = mockGet.mock.calls.map(call => call[0]);
        expect(asked).toEqual(expect.arrayContaining(['/drivers/Test%20Driver%20One/info', '/routes/summary', '/routes/1']));
        expect(asked).not.toContain('/drivers/Test%20Driver%20One');
    });

    test('a driver with no route says so and shows no riders', async () => {
        serve({ '/drivers/Nobody/info': { data: { name: 'Nobody', route: null, status: 'active', total_students: 0 }, status: 200 } });
        await loadDriverStudents('Nobody');
        expect(body().textContent).toBe('This driver has no route assigned.');
        expect(mockGet.mock.calls.map(call => call[0])).not.toContain('/routes/2');
    });

    test('a route with no active riders says so', async () => {
        serve({ '/drivers/Test%20Driver%20Two/info': { data: { name: 'Test Driver Two' }, status: 200 },
                '/routes/2': { data: { route: quiet, riders: [] }, status: 200 } });
        await loadDriverStudents('Test Driver Two');
        expect(body().textContent).toBe('No active riders on this route.');
    });

    test('rider names are shown as text and never become markup', async () => {
        serve({ '/routes/1': { data: { route: north, riders: [
            { id: 1, name: '<img src=x onerror=alert(1)>', admission_no: 'S-1', class_label: '5-A' }] }, status: 200 } });
        await loadDriverStudents('Test Driver One');
        expect(body().querySelector('img')).toBeNull();
        expect(body().textContent).toContain('<img src=x onerror=alert(1)>');
    });

    test('a refused role (403) is told the page is for the office', async () => {
        serve({ '/routes/summary': { error: 'Forbidden', status: 403 } });
        await loadDriverStudents('Test Driver One');
        expect(body().textContent).toBe('Transport routes are for the admin and the office clerk.');
    });

    test('a server error shows a note and does not throw', async () => {
        serve({ '/routes/summary': { error: 'boom', status: 500 } });
        await expect(loadDriverStudents('Test Driver One')).resolves.toBeUndefined();
        expect(body().textContent).toBe('Could not load the riders. Please try again.');
    });

    test('a rider list that fails shows a note', async () => {
        serve({ '/routes/1': { error: 'boom', status: 500 } });
        await loadDriverStudents('Test Driver One');
        expect(body().textContent).toBe('Could not load the riders. Please try again.');
    });

    test('a slow answer for an earlier driver never replaces the driver picked last', async () => {
        serve();
        let releaseFirst: (value: any) => void = () => {};
        const slow = new Promise(resolve => { releaseFirst = resolve; });
        const answer = mockGet.getMockImplementation()!;
        mockGet.mockImplementation(async (endpoint: string) =>
            endpoint === '/routes/summary' && mockGet.mock.calls.filter(c => c[0] === '/routes/summary').length === 1
                ? slow : answer(endpoint));
        const first = loadDriverStudents('Test Driver One');
        mockGet.mockImplementation(answer);
        await loadDriverStudents('Test Driver Two');          // answers at once: no active riders on Quiet Route
        releaseFirst({ data: summary, status: 200 });
        await first;
        expect(body().textContent).not.toContain('Asha');
    });
});
