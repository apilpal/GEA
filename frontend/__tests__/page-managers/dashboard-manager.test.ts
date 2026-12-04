import {
    describe,
    test,
    expect,
    beforeEach,
    afterEach,
    jest
} from '@jest/globals';

const mockGet = jest.fn();
const mockIsAuthenticated = jest.fn();

jest.unstable_mockModule('@/ts/services/api-service', () => ({
    apiService: {
        get: mockGet
    }
}));

jest.unstable_mockModule('@/ts/services/auth-service', () => ({
    authService: {
        isAuthenticated: mockIsAuthenticated
    }
}));

const { updateDashboardStats } = await import(
    '../../src/ts/page-managers/dashboard-manager'
);

describe('Dashboard Manager', () => {
    beforeEach(() => {
        document.body.innerHTML = `
            <div class="dashboard-container" data-dashboard>
                <div id="total-students-dash">0</div>
                <div id="total-drivers-dash">0</div>
            </div>
        `;

        jest.clearAllMocks();
        mockIsAuthenticated.mockResolvedValue(true);
        mockGet.mockResolvedValue({
            data: {
                total_students: 150,
                total_drivers: 25
            }
        });
    });

    afterEach(() => {
        document.body.innerHTML = '';
        jest.restoreAllMocks();
    });

    test('loads authenticated dashboard statistics', async () => {
        await updateDashboardStats();

        expect(mockIsAuthenticated).toHaveBeenCalled();
        expect(mockGet).toHaveBeenCalledWith('/reports/summary');
        expect(document.getElementById('total-students-dash')?.textContent)
            .toBe('150');
        expect(document.getElementById('total-drivers-dash')?.textContent)
            .toBe('25');
    });

    test('does not request statistics when user is unauthenticated', async () => {
        mockIsAuthenticated.mockResolvedValue(false);

        await updateDashboardStats();

        expect(mockGet).not.toHaveBeenCalled();
        expect(document.getElementById('total-students-dash')?.textContent)
            .toBe('0');
    });

    test('does not update statistics when response has no data', async () => {
        mockGet.mockResolvedValue({ error: 'Unavailable' });

        await updateDashboardStats();

        expect(document.getElementById('total-students-dash')?.textContent)
            .toBe('0');
        expect(document.getElementById('total-drivers-dash')?.textContent)
            .toBe('0');
    });

    test('updates statistics to zero when the authenticated API returns zero counts', async () => {
        document.body.innerHTML = `
            <div id="total-students-dash">Previous value</div>
            <div id="total-drivers-dash">Previous value</div>
        `;

        mockGet.mockResolvedValue({
            data: {
                total_students: 0,
                total_drivers: 0
            }
        });

        await updateDashboardStats();

        expect(document.getElementById('total-students-dash')?.textContent)
            .toBe('0');
        expect(document.getElementById('total-drivers-dash')?.textContent)
            .toBe('0');
    });

    test('updates statistics from the authenticated API', async () => {
        document.body.innerHTML = `
            <div id="total-students-dash">0</div>
            <div id="total-drivers-dash">0</div>
        `;

        await updateDashboardStats();

        expect(document.getElementById('total-students-dash')?.textContent)
            .toBe('150');
        expect(document.getElementById('total-drivers-dash')?.textContent)
            .toBe('25');
    });

    test('handles API errors without throwing', async () => {
        const error = new Error('Network error');
        mockGet.mockRejectedValue(error);
        const consoleSpy = jest.spyOn(console, 'error').mockImplementation(() => {});

        await expect(updateDashboardStats()).resolves.toBeUndefined();

        expect(consoleSpy).toHaveBeenCalledWith(
            'Failed to update dashboard stats:',
            error
        );
    });

    test('handles missing dashboard elements gracefully', async () => {
        document.body.innerHTML = '';

        await expect(updateDashboardStats()).resolves.toBeUndefined();

        expect(mockGet).toHaveBeenCalledWith('/reports/summary');
    });

    test('supports repeated dashboard updates', async () => {
        await updateDashboardStats();
        await updateDashboardStats();
        await updateDashboardStats();

        expect(mockGet).toHaveBeenCalledTimes(3);
    });
});
