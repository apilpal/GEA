import { apiService } from '@/ts/services/api-service';

interface StudentListItem {
    id: string;
    name: string;
    father_name?: string | null;
    class?: string | null;
    route?: string | null;
    status?: 'active' | 'inactive' | null;
}

interface StudentListResponse {
    students: StudentListItem[];
    total_count: number;
}

interface StudentListQuery {
    skip?: number;
    limit?: number;
    q?: string;
    class?: string;
    route?: string;
    status?: string;
    sort_by?: string;
    sort_order?: 'asc' | 'desc';
}

const DEFAULT_LIMIT = 25;
let currentQuery: Required<Pick<StudentListQuery, 'skip' | 'limit' | 'sort_by' | 'sort_order'>> & StudentListQuery = {
    skip: 0,
    limit: DEFAULT_LIMIT,
    sort_by: 'name',
    sort_order: 'asc'
};

let requestSequence = 0;
let listenersAttached = false;

function getStudentTable(): any {
    return document.querySelector('student-table');
}

function setTableState(state: 'loading' | 'error' | 'empty' | 'ready', message = ''): void {
    getStudentTable()?.setLoadState?.(state, message);
}

export async function loadStudentsForStudentsPage(
    query: StudentListQuery = currentQuery
): Promise<void> {
    currentQuery = {
        ...currentQuery,
        ...query
    };

    if (!listenersAttached) {
        document.addEventListener('student-list-query', (event: Event) => {
            const customEvent = event as CustomEvent<StudentListQuery>;
            void loadStudentsForStudentsPage(customEvent.detail || {});
        });
        listenersAttached = true;
    }

    const requestId = ++requestSequence;
    const params: Record<string, string> = {
        skip: String(currentQuery.skip),
        limit: String(currentQuery.limit),
        sort_by: currentQuery.sort_by,
        sort_order: currentQuery.sort_order
    };

    for (const key of ['q', 'class', 'route', 'status'] as const) {
        const value = currentQuery[key];
        if (value?.trim()) params[key] = value.trim();
        else delete params[key];
    }

    setTableState('loading');

    const response = await apiService.get<StudentListResponse>('/students/', params);

    // Ignore stale responses when a newer search/page request has completed.
    if (requestId !== requestSequence) return;

    if (response.error || !response.data) {
        setTableState('error', response.error || 'Could not load students. Please try again.');
        return;
    }

    const payload = response.data;
    if (!Array.isArray(payload.students) || !Number.isFinite(payload.total_count)) {
        setTableState('error', 'The server returned an invalid student list response.');
        return;
    }

    const table = getStudentTable();
    if (!table) return;

    table.setStudents(payload.students, payload.total_count);
    table.setLoadState?.(
        payload.total_count === 0 ? 'empty' : 'ready',
        payload.total_count === 0 ? 'No students match these filters.' : ''
    );
}

export function initializeStudentsPage(): void {
    void loadStudentsForStudentsPage({
        skip: 0,
        limit: DEFAULT_LIMIT,
        sort_by: 'name',
        sort_order: 'asc'
    });
}

// Keep the existing router/page entry point working.
export { initializeStudentsPage as setupStudentsPage };
