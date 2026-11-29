// Login Component - main authentication form component
import { BaseComponent } from '@/ts/components/core/index';
import { authContext } from './auth-context';
import { config } from '@/ts/config';

/** Credentials required for user login. */
interface LoginCredentials {
    /** Username or email address for authentication. */
    username_or_email: string;
    /** User password. */
    password: string;
}

/**
 * Custom web component that provides a login form with username/email and password fields.
 * Handles form submission, validation, loading states, and authentication via auth service.
 */
export class LoginComponent extends BaseComponent {
    private usernameInput: HTMLInputElement | null = null;
    private passwordInput: HTMLInputElement | null = null;
    private submitBtn: HTMLButtonElement | null = null;
    private errorDiv: HTMLElement | null = null;
    private bypassBtn: HTMLButtonElement | null = null;
    private loading: boolean = false;

    constructor() {
        super();
        this.bindMethods();
    }

    /**
     * Bind methods to maintain proper 'this' context.
     */
    private bindMethods(): void {
        this.handleSubmit = this.handleSubmit.bind(this);
        this.handleInputChange = this.handleInputChange.bind(this);
        this.clearError = this.clearError.bind(this);
        this.handleBypassLogin = this.handleBypassLogin.bind(this);
    }

    /**
     * Render the login form HTML and CSS into the shadow DOM.
     * Includes styled form fields, error display, and loading states.
     */
    protected performRender(): void {
        this.shadow.innerHTML = `
            <link rel="stylesheet" href="/styles/components/login-component.css">

            <form class="login-form">
                <h2>Login to Your Account</h2>

                <div class="form-group">
                    <label for="username">Username or Email</label>
                    <input
                        type="text"
                        id="username"
                        name="username_or_email"
                        required
                        autocomplete="username"
                        placeholder="Enter your username or email"
                    >
                </div>

                <div class="form-group">
                    <label for="password">Password</label>
                    <input
                        type="password"
                        id="password"
                        name="password"
                        required
                        autocomplete="current-password"
                        placeholder="Enter your password"
                    >
                </div>

                <div class="error-message" id="error-message">
                    <!-- Error messages will be displayed here -->
                </div>

                <button type="submit" class="submit-btn" id="submit-btn">
                    <div class="spinner"></div>
                    <span>Sign In</span>
                </button>

                <div id="bypass-section" class="is-hidden">
                    <button type="button" class="bypass-btn" id="bypass-btn">
                        ⚠️ Bypass Login (Dev Mode)
                    </button>
                    <div class="bypass-warning">
                        ⚠️ Development/Testing Mode - Use only in development environments
                    </div>
                </div>

                <div class="form-footer">
                    <p>Secure login with HttpOnly cookies</p>
                </div>
            </form>
        `;

        this.setupElementReferences();
    }

    /**
     * Set up references to form elements after rendering.
     */
    private setupElementReferences(): void {
        this.usernameInput = this.$('#username') as HTMLInputElement;
        this.passwordInput = this.$('#password') as HTMLInputElement;
        this.submitBtn = this.$('#submit-btn') as HTMLButtonElement;
        this.errorDiv = this.$('#error-message') as HTMLElement;
        this.bypassBtn = this.$('#bypass-btn') as HTMLButtonElement;
        
        // Show bypass section if enabled
        this.updateBypassSectionVisibility();
    }

    /**
     * Update the visibility of the bypass section based on configuration.
     */
    private updateBypassSectionVisibility(): void {
        const bypassSection = this.$('#bypass-section') as HTMLElement;
        if (bypassSection) {
            bypassSection.classList.toggle('is-hidden', !config.enableLoginBypass);
            
            if (config.enableLoginBypass) {
                console.log('Bypass login enabled, showing bypass button for user:', config.loginBypassUser);
            }
        }
    }

    /**
     * Set up event listeners for form submission and input changes.
     */
    protected setupEventListeners(): void {
        const form = this.$('.login-form') as HTMLFormElement;
        if (form) {
            form.addEventListener('submit', this.handleSubmit);
        }

        if (this.usernameInput) {
            this.usernameInput.addEventListener('input', this.handleInputChange);
        }

        if (this.passwordInput) {
            this.passwordInput.addEventListener('input', this.handleInputChange);
        }

        if (this.bypassBtn) {
            this.bypassBtn.addEventListener('click', this.handleBypassLogin);
        }
    }

    /**
     * Handle input changes by clearing any displayed errors.
     */
    private handleInputChange(): void {
        // Clear error when user starts typing
        this.clearError();
    }

    /**
     * Handle form submission by validating inputs and attempting login.
     * @param {Event} e - The form submit event.
     */
    private async handleSubmit(e: Event): Promise<void> {
        e.preventDefault();

        if (this.loading) return;

        const credentials: LoginCredentials = {
            username_or_email: this.usernameInput?.value?.trim() || '',
            password: this.passwordInput?.value || ''
        };

        if (!credentials.username_or_email || !credentials.password) {
            this.showError('Please enter both username/email and password');
            return;
        }

        await this.attemptLogin(credentials);
    }

    /**
     * Attempt to log in with the provided credentials via the auth context.
     * @param {LoginCredentials} credentials - User login credentials.
     */
    private async attemptLogin(credentials: LoginCredentials): Promise<void> {
        this.setLoading(true);
        this.clearError();

        try {
            await authContext.login(credentials);
            // Login successful - auth context handles state updates
        } catch (error) {
            this.showError((error as Error).message || 'Login failed');
        } finally {
            this.setLoading(false);
        }
    }

    /**
     * Handle bypass login button click.
     */
    private async handleBypassLogin(): Promise<void> {
        if (this.loading) return;

        console.log('Bypass login clicked');
        this.setLoading(true);
        this.clearError();

        try {
            await authContext.loginWithBypass();
            // Bypass login successful - auth context handles state updates
        } catch (error) {
            this.showError((error as Error).message || 'Bypass login failed');
        } finally {
            this.setLoading(false);
        }
    }

    /**
     * Set the loading state of the form, updating UI elements accordingly.
     * @param {boolean} loading - Whether the form is in a loading state.
     */
    private setLoading(loading: boolean): void {
        this.loading = loading;

        if (this.submitBtn) {
            this.submitBtn.disabled = loading;
            this.submitBtn.classList.toggle('loading', loading);
            const span = this.submitBtn.querySelector('span');
            if (span) {
                span.textContent = loading ? 'Signing In...' : 'Sign In';
            }
        }
    }

    /**
     * Display an error message in the form's error area.
     * @param {string} message - The error message to display.
     */
    private showError(message: string): void {
        if (this.errorDiv) {
            this.errorDiv.textContent = message;
            this.errorDiv.classList.add('show');
        }
    }

    /**
     * Clear any displayed error message.
     */
    private clearError(): void {
        if (this.errorDiv) {
            this.errorDiv.textContent = '';
            this.errorDiv.classList.remove('show');
        }
    }

    /**
     * Reset the form to its initial state, clearing inputs and errors.
     */
    public reset(): void {
        if (this.usernameInput) this.usernameInput.value = '';
        if (this.passwordInput) this.passwordInput.value = '';
        this.clearError();
        this.setLoading(false);
    }

    /**
     * Focus the username input field for accessibility.
     */
    public focusUsername(): void {
        if (this.usernameInput) {
            this.usernameInput.focus();
        }
    }
}

// Component is now registered via the unified registry system
// customElements.define('login-component', LoginComponent); // Removed - handled by registry.ts
