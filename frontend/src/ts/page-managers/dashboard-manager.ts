import { apiService } from '@/ts/services/api-service';
import { authService } from '@/ts/services/auth-service';

/** Fetch and update dashboard statistics for authenticated users. */
export async function updateDashboardStats(): Promise<void> {
    try {
        if (!(await authService.isAuthenticated())) return;

        const response = await apiService.get('/reports/summary');
        if (!response.data) return;

        const summary = response.data as any;
        const hasRealData =
            (summary.total_students || 0) > 0 ||
            (summary.total_drivers || 0) > 0;

        if (!hasRealData && document.querySelector('[data-demo-data-notice]')) {
            return;
        }

        const students = document.getElementById('total-students-dash');
        const drivers = document.getElementById('total-drivers-dash');

        if (students) students.textContent = String(summary.total_students || 0);
        if (drivers) drivers.textContent = String(summary.total_drivers || 0);
    } catch (error) {
        console.error('Failed to update dashboard stats:', error);
    }
}
