import { escapeHtml as escapeStudentProfileHtml } from './students/student-profile-card';
import { escapeHtml as escapeDriverInfoHtml } from './drivers/driver-info';

describe('SEC-1 server text rendering', () => {
    const attack = '<img src=x onerror=alert(1)>';

    it('escapes malicious student profile values before HTML interpolation', () => {
        expect(escapeStudentProfileHtml(attack)).toBe(
            '&lt;img src=x onerror=alert(1)&gt;'
        );
        expect(escapeStudentProfileHtml(`" onmouseover="alert(1)`)).toBe(
            '&quot; onmouseover=&quot;alert(1)'
        );
    });

    it('escapes malicious driver values before HTML interpolation', () => {
        expect(escapeDriverInfoHtml(attack)).toBe(
            '&lt;img src=x onerror=alert(1)&gt;'
        );
        expect(escapeDriverInfoHtml(`' autofocus onfocus='alert(1)`)).toBe(
            '&#39; autofocus onfocus=&#39;alert(1)'
        );
    });

    it('handles nullish values without rendering literal null or undefined', () => {
        expect(escapeStudentProfileHtml(null)).toBe('');
        expect(escapeDriverInfoHtml(undefined)).toBe('');
    });
});
