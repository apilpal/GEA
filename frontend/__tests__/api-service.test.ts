import { apiService } from '../src/ts/services/api-service';

type ResponseOptions = {
    ok?: boolean;
    status?: number;
    statusText?: string;
    contentType?: string;
};

function mockResponse(payload: unknown, options: ResponseOptions = {}) {
    const {
        ok = true,
        status = 200,
        statusText = 'OK',
        contentType = 'application/json'
    } = options;

    return {
        ok,
        status,
        statusText,
        headers: {
            get: jest.fn((name: string) =>
                name.toLowerCase() === 'content-type' ? contentType : null
            )
        },
        json: jest.fn().mockResolvedValue(payload),
        text: jest.fn().mockResolvedValue(
            typeof payload === 'string' ? payload : JSON.stringify(payload)
        )
    };
}

const fetchMock = () => global.fetch as jest.Mock;

describe('API Service', () => {
    const originalFetch = global.fetch;

    beforeEach(() => {
        global.fetch = jest.fn() as unknown as typeof fetch;
        jest.clearAllMocks();
    });

    afterEach(() => {
        global.fetch = originalFetch;
    });

    describe('GET requests', () => {
        test('returns data and status for a successful request', async () => {
            const payload = { students: [{ id: 1 }] };
            fetchMock().mockResolvedValueOnce(mockResponse(payload));

            const result = await apiService.get('/students');

            expect(result.data).toEqual(payload);
            expect(result.status).toBe(200);
            expect(result.error).toBeUndefined();

            const [url, options] = fetchMock().mock.calls[0];
            expect(url).toBe('http://127.0.0.1:8000/api/students');
            expect(options.method).toBe('GET');
            expect(options.credentials).toBe('include');
            expect(options.headers.get('Accept')).toBe('application/json');
            expect(options.headers.get('Content-Type')).toBeNull();
            expect(options.signal).toBeInstanceOf(AbortSignal);
        });

        test('supports query parameters', async () => {
            fetchMock().mockResolvedValueOnce(mockResponse({ students: [] }));

            await apiService.get('/students', { page: '1', limit: '10' });

            const [url] = fetchMock().mock.calls[0];
            expect(url).toBe(
                'http://127.0.0.1:8000/api/students?page=1&limit=10'
            );
        });

        test('preserves query parameters already in the endpoint', async () => {
            fetchMock().mockResolvedValueOnce(mockResponse({ students: [] }));

            await apiService.get('/students?page=1&limit=10');

            const [url] = fetchMock().mock.calls[0];
            expect(url).toBe(
                'http://127.0.0.1:8000/api/students?page=1&limit=10'
            );
        });

        test('returns a structured error for HTTP failures', async () => {
            fetchMock().mockResolvedValueOnce(
                mockResponse(
                    { detail: 'Not found' },
                    { ok: false, status: 404, statusText: 'Not Found' }
                )
            );

            const result = await apiService.get('/missing');

            expect(result.error).toBe('Not found');
            expect(result.status).toBe(404);
            expect(result.message).toBe('Not Found');
            expect(result.timestamp).toBeDefined();
        });

        test('returns a structured error for network failures', async () => {
            fetchMock().mockRejectedValueOnce(new Error('Network error'));

            const result = await apiService.get('/test');

            expect(result.error).toBe('Network error');
            expect(result.data).toBeUndefined();
            expect(result.timestamp).toBeDefined();
        });
    });

    describe('POST requests', () => {
        test('sends JSON and returns the response data', async () => {
            const body = { name: 'John', age: 25 };
            const payload = { id: 1, ...body };
            fetchMock().mockResolvedValueOnce(mockResponse(payload));

            const result = await apiService.post('/users', body);

            expect(result.data).toEqual(payload);
            expect(result.status).toBe(200);

            const [url, options] = fetchMock().mock.calls[0];
            expect(url).toBe('http://127.0.0.1:8000/api/users');
            expect(options.method).toBe('POST');
            expect(options.body).toBe(JSON.stringify(body));
            expect(options.headers.get('Content-Type')).toBe('application/json');
            expect(options.credentials).toBe('include');
        });

        test('supports a null request body', async () => {
            fetchMock().mockResolvedValueOnce(mockResponse({ success: true }));

            await apiService.post('/reset', null);

            const [, options] = fetchMock().mock.calls[0];
            expect(options.body).toBe('null');
            expect(options.headers.get('Content-Type')).toBe('application/json');
        });

        test('does not add a body when the request data is undefined', async () => {
            fetchMock().mockResolvedValueOnce(mockResponse({ success: true }));

            await apiService.post('/reset', undefined);

            const [, options] = fetchMock().mock.calls[0];
            expect(options.body).toBeUndefined();
            expect(options.headers.get('Content-Type')).toBeNull();
        });

        test('returns a structured error when JSON serialization fails', async () => {
            const circular: Record<string, unknown> = { name: 'test' };
            circular.self = circular;

            const result = await apiService.post('/test', circular);

            expect(result.error).toContain('circular');
            expect(fetchMock()).not.toHaveBeenCalled();
        });
    });

    describe('PUT requests', () => {
        test('sends JSON and returns the response data', async () => {
            const body = { name: 'Updated John' };
            const payload = { id: 1, ...body };
            fetchMock().mockResolvedValueOnce(mockResponse(payload));

            const result = await apiService.put('/users/1', body);

            expect(result.data).toEqual(payload);

            const [url, options] = fetchMock().mock.calls[0];
            expect(url).toBe('http://127.0.0.1:8000/api/users/1');
            expect(options.method).toBe('PUT');
            expect(options.body).toBe(JSON.stringify(body));
            expect(options.headers.get('Content-Type')).toBe('application/json');
        });
    });

    describe('DELETE requests', () => {
        test('returns response data for a successful DELETE', async () => {
            fetchMock().mockResolvedValueOnce(mockResponse({ deleted: true }));

            const result = await apiService.delete('/users/1');

            expect(result.data).toEqual({ deleted: true });

            const [url, options] = fetchMock().mock.calls[0];
            expect(url).toBe('http://127.0.0.1:8000/api/users/1');
            expect(options.method).toBe('DELETE');
            expect(options.body).toBeUndefined();
            expect(options.credentials).toBe('include');
        });
    });

    describe('Response handling', () => {
        test('reads plain-text responses', async () => {
            fetchMock().mockResolvedValueOnce(
                mockResponse('Export content', { contentType: 'text/plain' })
            );

            const result = await apiService.get<string>('/export');

            expect(result.data).toBe('Export content');
        });

        test('handles an empty 204 response', async () => {
            fetchMock().mockResolvedValueOnce(
                mockResponse(undefined, { status: 204 })
            );

            const result = await apiService.delete('/users/1');

            expect(result.status).toBe(204);
            expect(result.data).toBeUndefined();
            expect(result.error).toBeUndefined();
        });

        test('handles malformed JSON without throwing', async () => {
            const response = mockResponse(undefined);
            response.json.mockRejectedValueOnce(new SyntaxError('Invalid JSON'));
            fetchMock().mockResolvedValueOnce(response);

            const result = await apiService.get('/test');

            expect(result.error).toBeUndefined();
            expect(result.status).toBe(200);
            expect(result.data).toBeUndefined();
        });

        test('uses text details for non-JSON HTTP errors', async () => {
            fetchMock().mockResolvedValueOnce(
                mockResponse('Invalid payload structure', {
                    ok: false,
                    status: 400,
                    statusText: 'Bad Request',
                    contentType: 'text/plain'
                })
            );

            const result = await apiService.post('/validate', { invalid: true });

            expect(result.error).toBe('Invalid payload structure');
            expect(result.status).toBe(400);
        });
    });

    describe('Request configuration', () => {
        test('uses the configured API base URL', async () => {
            fetchMock().mockResolvedValueOnce(mockResponse({}));

            await apiService.get('/endpoint');

            expect(fetchMock().mock.calls[0][0]).toBe(
                'http://127.0.0.1:8000/api/endpoint'
            );
        });

        test('handles endpoints with and without a leading slash', async () => {
            fetchMock()
                .mockResolvedValueOnce(mockResponse({}))
                .mockResolvedValueOnce(mockResponse({}));

            await apiService.get('/endpoint');
            await apiService.get('endpoint');

            expect(fetchMock().mock.calls[0][0]).toBe(
                'http://127.0.0.1:8000/api/endpoint'
            );
            expect(fetchMock().mock.calls[1][0]).toBe(
                'http://127.0.0.1:8000/api/endpoint'
            );
        });

        test('returns a timeout error for an aborted request', async () => {
            const abortError = new Error('Request aborted');
            abortError.name = 'AbortError';
            fetchMock().mockRejectedValueOnce(abortError);

            const result = await apiService.get('/slow');

            expect(result.error).toMatch(/^Request timed out after \d+ms$/);
        });

        test('healthCheck returns true for a successful response', async () => {
            fetchMock().mockResolvedValueOnce(mockResponse({ status: 'ok' }));

            await expect(apiService.healthCheck()).resolves.toBe(true);
        });

        test('healthCheck returns false when the request fails', async () => {
            fetchMock().mockRejectedValueOnce(new Error('Unavailable'));

            await expect(apiService.healthCheck()).resolves.toBe(false);
        });
    });
});
