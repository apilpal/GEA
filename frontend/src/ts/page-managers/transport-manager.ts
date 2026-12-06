// Transport page manager
import { apiService } from '@/ts/services/api-service';
import { escapeHtml } from '../utils/escape';
import type { Rider, RouteSummary } from './transport-routes';

/**
 * Loads available drivers for the transport page and populates the driver selection dropdown.
 * Sets up change event handler for driver selection if not already attached.
 * @returns {Promise<void>} Resolves when drivers are loaded and dropdown populated.
 */

export async function loadDriversForTransportPage(): Promise<void> {
    try {
        const response = await apiService.get('/drivers/');
        const drivers = (response.data as any)?.drivers || response.data;

        const driverSelect = document.getElementById('driver-select') as HTMLSelectElement;
        if (driverSelect && drivers && Array.isArray(drivers)) {
            // Clear existing options except the first one
            while (driverSelect.options.length > 1) {
                driverSelect.remove(1);
            }

            // Add driver options
            drivers.forEach((driver: any) => {
                const option = document.createElement('option');
                option.value = driver.name || driver.route || '';
                option.textContent = driver.name || driver.route || '';
                driverSelect.appendChild(option);
            });

            // Setup change handler once
            if (!driverSelect.hasAttribute('data-handler-attached')) {
                driverSelect.addEventListener('change', handleDriverSelection);
                driverSelect.setAttribute('data-handler-attached', 'true');
            }
        }
    } catch (error) {
        console.error('Failed to load drivers:', error);
    }
}

/**
 * Handles driver selection changes from the dropdown: shows that driver's real route and riders.
 * @param {Event} event - The change event from the select element.
 */
function handleDriverSelection(event: Event) {
    const select = event.target as HTMLSelectElement;
    const selectedDriver = select.value;

    if (selectedDriver) {
        void loadDriverStudents(selectedDriver);
    } else {
        lastDriverRequest += 1;
        showRiderMessage(CHOOSE_DRIVER);
    }
}

const CHOOSE_DRIVER = 'Choose a driver above to see the students on their route.';
const NOT_ALLOWED = 'Transport routes are for the admin and the office clerk.';
const RIDERS_FAILED = 'Could not load the riders. Please try again.';

// A slow answer for a driver picked earlier must never replace the driver picked last.
let lastDriverRequest = 0;

/** Puts one plain line in the Route Details table (never markup). */
function showRiderMessage(text: string): void {
    const body = document.getElementById('driver-table-body');
    if (!body) return;
    const cell = document.createElement('td');
    cell.colSpan = 5;
    cell.className = 'loading-cell';
    cell.textContent = text;
    const row = document.createElement('tr');
    row.append(cell);
    body.replaceChildren(row);
}

/** Lists the riders of a route: number, route, name, class and admission number, all as text. */
function showRiders(route: RouteSummary, riders: Rider[]): void {
    const body = document.getElementById('driver-table-body');
    if (!body) return;
    if (riders.length === 0) {
        showRiderMessage('No active riders on this route.');
        return;
    }
    body.replaceChildren(...riders.map((rider, index) => {
        const row = document.createElement('tr');
        for (const text of [String(index + 1), route.name, rider.name, rider.class_label, rider.admission_no ?? '–']) {
            const cell = document.createElement('td');
            cell.textContent = text;
            row.append(cell);
        }
        return row;
    }));
}

/**
 * Shows a driver's real route and riders. Everything comes from the database:
 * the driver card from GET /drivers/{name}/info, the riders from the route that has this driver
 * (GET /routes/summary, then GET /routes/{id}). Nothing is guessed: a driver with no route says so.
 * @param {string} driverName - The name of the driver chosen in the dropdown.
 * @returns {Promise<void>} Resolves when the table has been updated. It never throws.
 */
export async function loadDriverStudents(driverName: string): Promise<void> {
    const request = ++lastDriverRequest;
    showRiderMessage('Loading riders…');
    try {
        const [info, summary] = await Promise.all([
            apiService.get<any>(`/drivers/${encodeURIComponent(driverName)}/info`),
            apiService.get<{ routes: RouteSummary[] }>('/routes/summary')
        ]);
        if (request !== lastDriverRequest) return;

        const card = document.querySelector('driver-info') as any;
        if (card && info.data && !info.error) card.setDriverInfo(info.data);

        if (summary.status === 403) return showRiderMessage(NOT_ALLOWED);
        if (summary.error || !summary.data) return showRiderMessage(RIDERS_FAILED);
        const route = summary.data.routes.find(item => item.driver_name === driverName);
        if (!route) return showRiderMessage('This driver has no route assigned.');

        const detail = await apiService.get<{ route: RouteSummary; riders: Rider[] }>(`/routes/${route.route_id}`);
        if (request !== lastDriverRequest) return;
        if (detail.status === 403) return showRiderMessage(NOT_ALLOWED);
        if (detail.error || !detail.data) return showRiderMessage(RIDERS_FAILED);
        showRiders(route, detail.data.riders);
    } catch (error) {
        console.error('Failed to load driver riders:', error);
        if (request === lastDriverRequest) showRiderMessage(RIDERS_FAILED);
    }
}

/**
 * Loads and displays all drivers in the drivers table.
 * Populates the table with driver information including name, route, vehicle, contact, status, and student count.
 * @returns {Promise<void>} Resolves when drivers table is loaded and populated.
 */
export async function loadAllDriversTable(): Promise<void> {
    try {
        const response = await apiService.get('/drivers/');
        const drivers = (response.data as any)?.drivers || response.data;

        const tableBody = document.getElementById('drivers-table-body');
        if (tableBody && drivers && Array.isArray(drivers)) {
            tableBody.innerHTML = '';

            drivers.forEach((driver: any) => {
                const row = document.createElement('tr');
                row.innerHTML = `
                    <td>${escapeHtml(driver.name || 'N/A')}</td>
                    <td>${escapeHtml(driver.route || 'N/A')}</td>
                    <td>${escapeHtml(driver.vehicle_number || 'N/A')}</td>
                    <td>${escapeHtml(driver.contact_number || 'N/A')}</td>
                    <td><span class="status-${escapeHtml(driver.status || 'active')}">${escapeHtml((driver.status || 'active').toUpperCase())}</span></td>
                    <td>${escapeHtml(driver.total_students || 0)}</td>
                `;
                tableBody.appendChild(row);
            });
        }
    } catch (error) {
        console.error('Failed to load drivers table:', error);
        const tableBody = document.getElementById('drivers-table-body');
        if (tableBody) {
            tableBody.innerHTML = `
                <tr>
                    <td colspan="6" class="loading-cell">
                        Failed to load drivers data. Please try again.
                    </td>
                </tr>
            `;
        }
    }
}

/**
 * Refreshes the drivers data and updates the UI.
 * Shows loading state on the refresh button during the operation.
 * @returns {Promise<void>} Resolves when drivers are refreshed successfully.
 */
export async function refreshDrivers(): Promise<void> {
    const refreshBtn = document.getElementById('refresh-drivers-btn') as HTMLButtonElement;
    if (!refreshBtn) return;

    // Show loading state
    const originalContent = refreshBtn.innerHTML;
    refreshBtn.innerHTML = '<icon-spinner size="16"></icon-spinner> Refreshing...';
    refreshBtn.disabled = true;

    try {
        // Reload drivers
        await loadDriversForTransportPage();
        showToast('Drivers refreshed successfully', 'success');
    } catch (error) {
        console.error('Failed to refresh drivers:', error);
        showToast('Failed to refresh drivers', 'error');
    } finally {
        // Restore original state
        refreshBtn.innerHTML = originalContent;
        refreshBtn.disabled = false;
    }
}

/**
 * Displays a toast notification with the specified message and type.
 * @param {string} message - The message to display in the toast.
 * @param {'success' | 'error' | 'info'} type - The type of toast notification.
 */
function showToast(message: string, type: 'success' | 'error' | 'info' = 'info') {
    const toastContainer = document.getElementById('toast-container');
    if (!toastContainer) return;

    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;

    const iconMap = {
        success: 'check-circle',
        error: 'exclamation-circle',
        info: 'info-circle'
    };

    toast.innerHTML = `
        <icon-${iconMap[type]} size="16"></icon-${iconMap[type]}>
        <span>${escapeHtml(message)}</span>
        <button class="toast-close" >
            <icon-times size="12"></icon-times>
        </button>
    `;

    toast.querySelector<HTMLButtonElement>('.toast-close')
        ?.addEventListener('click', () => toast.remove());

    toastContainer.appendChild(toast);

    // Auto remove after 5 seconds
    setTimeout(() => {
        if (toast.parentElement) {
            toast.remove();
        }
    }, 5000);
}