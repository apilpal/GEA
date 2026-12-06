// Custom Element: Driver Info
import { BaseComponent } from '@/ts/components/core/index';
import type { DriverInfoData } from './types';
import { escapeHtml } from '../../utils/escape';
export { escapeHtml };

/**
 * Custom web component that displays driver information in a card format.
 * Shows driver name, avatar, student count, route, and status information.
 */

class DriverInfo extends BaseComponent {
    /** Current driver data being displayed */
    private driver: DriverInfoData | null = null;
    /** Number of students assigned to this driver */
    private studentCount: number = 0;

    constructor() {
        super();
    }

    connectedCallback() {
        super.connectedCallback();
    }

    /**
     * Renders the driver information card with avatar, name, student count, route, and status.
     * Creates a visual card layout using shadow DOM.
     */
    protected render(): void {
        const shadow = this.shadowRoot!;
        const driver = this.driver;
        // Nothing is made up: with no driver chosen the card says so, and a missing route or status shows a dash.
        const title = driver ? driver.name : 'No driver selected';
        const initial = driver ? driver.name.charAt(0).toUpperCase() : '–';
        const count = driver ? `${this.studentCount} ${this.studentCount === 1 ? 'Student' : 'Students'}` : 'Choose a driver to see their route';
        const route = driver ? (driver.route || 'No route') : '–';
        const status = driver?.status ? driver.status.charAt(0).toUpperCase() + driver.status.slice(1) : '–';
        const statusClass = driver?.status ? `status-${driver.status}` : '';

        shadow.innerHTML = `
            <div class="driver-info-card">
                <div class="driver-header">
                    <div class="driver-avatar">${escapeHtml(initial)}</div>
                    <div class="driver-details">
                        <h3>${escapeHtml(title)}</h3>
                        <p class="student-count">${escapeHtml(count)}</p>
                    </div>
                </div>
                <div class="driver-stats">
                    <div class="stat-item">
                        <span class="stat-label">Route:</span>
                        <span class="stat-value">${escapeHtml(route)}</span>
                    </div>
                    <div class="stat-item">
                        <span class="stat-label">Status:</span>
                        <span class="stat-value ${escapeHtml(statusClass)}">${escapeHtml(status)}</span>
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * Sets up event listeners for the component.
     * Currently empty but can be extended for interactive features.
     */
    protected setupEventListeners(): void {
        // Add any event listeners if needed
    }

    /**
     * Updates the student count for this driver and triggers re-render.
     * @param {number} count - The number of students assigned to this driver
     */
    setStudentCount(count: number) {
        if (this.studentCount === count) {
            return; // No change, skip render
        }
        this.studentCount = count;
        if (this.driver) {
            this.driver.total_students = count;
            this.markForRender();
        }
    }

    /**
     * Sets complete driver information from a DriverInfoData object.
     * @param {DriverInfoData} info - Complete driver information object
     */
    setDriverInfo(info: DriverInfoData) {
        if (this.driver === info || (this.driver && JSON.stringify(this.driver) === JSON.stringify(info))) {
            return; // No change, skip render
        }
        this.driver = info;
        this.studentCount = info.total_students || 0;
        this.markForRender();
    }

}

// Export for use in other modules
export { DriverInfo };
export type { DriverInfoData };