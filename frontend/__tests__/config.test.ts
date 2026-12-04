import { config } from '../src/ts/config';

describe('Application configuration', () => {
    test('provides the expected default API and application settings', () => {
        expect(config.apiBaseUrl).toBe('http://127.0.0.1:8000/api');
        expect(config.apiTimeout).toBe(10000);
        expect(config.appName).toBe('School Management System');
        expect(config.appVersion).toBe('1.0.0');
        expect(config.appEnv).toBe('development');
        expect(config.authRefreshThreshold).toBe(517300);
    });

    test('uses safe default feature and service settings', () => {
        expect(config.enableDebugMode).toBe(false);
        expect(config.enableAnalytics).toBe(false);
        expect(config.enableErrorReporting).toBe(false);
        expect(config.enableServiceWorker).toBe(false);
        expect(config.enableDarkMode).toBe(true);
        expect(config.defaultTheme).toBe('light');
        expect(config.cacheExpiry).toBe(3600000);
        expect(config.apiRateLimit).toBe(100);
        expect(config.apiRateWindow).toBe(60000);
    });

    test('reports the active environment and display name', () => {
        expect(config.isDevelopment).toBe(true);
        expect(config.isProduction).toBe(false);
        expect(config.isTest).toBe(false);
        expect(config.baseUrl).toBe(config.apiBaseUrl);
        expect(config.fullAppName).toBe('School Management System (Dev)');
    });

    test('leaves optional integrations unset by default', () => {
        expect(config.googleMapsApiKey).toBeUndefined();
        expect(config.sentryDsn).toBeUndefined();
        expect(config.gaTrackingId).toBeUndefined();
        expect(config.mixpanelToken).toBeUndefined();
        expect(config.cspReportUri).toBeUndefined();
        expect(config.cdnBaseUrl).toBeUndefined();
    });
});
