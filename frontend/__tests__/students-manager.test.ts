import {
    afterEach,
    beforeEach,
    describe,
    expect,
    jest,
    test
} from '@jest/globals';

const mockGet = jest.fn();

jest.unstable_mockModule('@/ts/services/api-service', () => ({
    apiService: {
        get: mockGet
    }
}));

const { loadStudentsForStudentsPage } = await import(
    '../src/ts/page-managers/students-manager'
);

const students = [
    {
        id: 'S-001',
        name: 'Asha',
        father_name: 'Arun',
        class: '5',
        route: 'North',
        status: 'active'
    },
    {
        id: 'S-002',
        name: 'Bina',
        father_name: 'Balu',
        class: '5',
        route: 'North',
        status: 'active'
    }
];

function attachStudentTable() {
    const table = document.createElement('student-table') as HTMLElement & {
        setStudents: jest.Mock;
        setLoadState: jest.Mock;
    };

    table.setStudents = jest.fn();
    table.setLoadState = jest.fn();
    document.body.appendChild(table);
    return table;
}

function successResponse(data: unknown) {
    return { data };
}

describe('Students Manager — server-side list', () => {
    let table: ReturnType<typeof attachStudentTable>;

    beforeEach(() => {
        document.body.innerHTML = '';
        jest.clearAllMocks();
        table = attachStudentTable();
        mockGet.mockResolvedValue(successResponse({
            students,
            total_count: 42
        }));
    });

    afterEach(() => {
        document.body.innerHTML = '';
    });

    test('loads the first page with server pagination and sorting', async () => {
        await loadStudentsForStudentsPage({
            skip: 0,
            limit: 25,
            sort_by: 'name',
            sort_order: 'asc',
            q: '',
            class: '',
            route: '',
            status: ''
        });

        expect(mockGet).toHaveBeenCalledWith('/students/', {
            skip: '0',
            limit: '25',
            sort_by: 'name',
            sort_order: 'asc'
        });
        expect(table.setStudents).toHaveBeenCalledWith(students, 42);
        expect(table.setLoadState).toHaveBeenLastCalledWith('ready', '');
    });

    test('sends search and all active filters to the API', async () => {
        await loadStudentsForStudentsPage({
            skip: 0,
            limit: 25,
            q: ' Asha ',
            class: ' 5 ',
            route: ' North ',
            status: 'active',
            sort_by: 'name',
            sort_order: 'desc'
        });

        expect(mockGet).toHaveBeenCalledWith('/students/', {
            skip: '0',
            limit: '25',
            q: 'Asha',
            class: '5',
            route: 'North',
            status: 'active',
            sort_by: 'name',
            sort_order: 'desc'
        });
    });

    test('loads a later page using the requested offset', async () => {
        await loadStudentsForStudentsPage({
            skip: 25,
            limit: 25,
            q: '',
            class: '',
            route: '',
            status: '',
            sort_by: 'name',
            sort_order: 'asc'
        });

        expect(mockGet).toHaveBeenCalledWith('/students/', expect.objectContaining({
            skip: '25',
            limit: '25'
        }));
    });

    test('shows an API error instead of treating it as an empty list', async () => {
        mockGet.mockResolvedValue({ error: 'Access denied' });

        await loadStudentsForStudentsPage({
            skip: 0,
            limit: 25,
            q: '',
            class: '',
            route: '',
            status: '',
            sort_by: 'name',
            sort_order: 'asc'
        });

        expect(table.setStudents).not.toHaveBeenCalled();
        expect(table.setLoadState).toHaveBeenLastCalledWith('error', 'Access denied');
    });

    test('rejects malformed server list responses', async () => {
        mockGet.mockResolvedValue(successResponse({
            students: 'not-an-array',
            total_count: 10
        }));

        await loadStudentsForStudentsPage({
            skip: 0,
            limit: 25,
            q: '',
            class: '',
            route: '',
            status: '',
            sort_by: 'name',
            sort_order: 'asc'
        });

        expect(table.setStudents).not.toHaveBeenCalled();
        expect(table.setLoadState).toHaveBeenLastCalledWith(
            'error',
            'The server returned an invalid student list response.'
        );
    });

    test('represents a valid zero-result response as empty', async () => {
        mockGet.mockResolvedValue(successResponse({
            students: [],
            total_count: 0
        }));

        await loadStudentsForStudentsPage({
            skip: 0,
            limit: 25,
            q: 'No matching student',
            class: '',
            route: '',
            status: '',
            sort_by: 'name',
            sort_order: 'asc'
        });

        expect(table.setStudents).toHaveBeenCalledWith([], 0);
        expect(table.setLoadState).toHaveBeenLastCalledWith(
            'empty',
            'No students match these filters.'
        );
    });

    test('query events trigger a new server request', async () => {
        await loadStudentsForStudentsPage({
            skip: 0,
            limit: 25,
            q: '',
            class: '',
            route: '',
            status: '',
            sort_by: 'name',
            sort_order: 'asc'
        });

        mockGet.mockClear();

        document.dispatchEvent(new CustomEvent('student-list-query', {
            detail: {
                skip: 25,
                limit: 25,
                q: 'Bina',
                class: '',
                route: '',
                status: '',
                sort_by: 'name',
                sort_order: 'desc'
            }
        }));

        await Promise.resolve();
        await Promise.resolve();

        expect(mockGet).toHaveBeenCalledWith('/students/', expect.objectContaining({
            skip: '25',
            q: 'Bina',
            sort_order: 'desc'
        }));
    });

    test('does not allow an older response to overwrite a newer request', async () => {
        let resolveFirst!: (value: unknown) => void;
        const firstResponse = new Promise(resolve => {
            resolveFirst = resolve;
        });

        mockGet
            .mockReturnValueOnce(firstResponse)
            .mockResolvedValueOnce(successResponse({
                students: [students[1]],
                total_count: 1
            }));

        const firstLoad = loadStudentsForStudentsPage({
            skip: 0,
            limit: 25,
            q: '',
            class: '',
            route: '',
            status: '',
            sort_by: 'name',
            sort_order: 'asc'
        });

        await loadStudentsForStudentsPage({
            skip: 25,
            limit: 25,
            q: 'Bina',
            class: '',
            route: '',
            status: '',
            sort_by: 'name',
            sort_order: 'asc'
        });

        table.setStudents.mockClear();

        resolveFirst(successResponse({
            students,
            total_count: 42
        }));
        await firstLoad;

        expect(table.setStudents).not.toHaveBeenCalled();
    });
});
