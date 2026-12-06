// Custom Element: Student Table
import { BaseComponent } from '@/ts/components/core/index';
import { escapeHtml } from '../../utils/escape';

/**
 * Interface representing a student record with all possible fields.
 * Used for displaying and managing student data in table format.
 * Contains comprehensive student information including personal details, contact info, and transportation data.
 */

interface Student {
    id: string;
    name: string;
    father_name?: string | null;
    class?: string | null;
    route?: string | null;
    status?: 'active' | 'inactive' | null;
}

/**
 * Custom HTMLElement that displays student data in an interactive table format.
 * Supports sorting, searching, and CRUD operations on student records.
 * Uses lazy rendering for large datasets to improve performance.
 */
class StudentTable extends BaseComponent {
    /** Current server page of students. */
    private students: Student[] = [];
    private totalCount = 0;
    private readonly pageSize = 25;
    private currentSkip = 0;
    private sortColumn = 'name';
    private sortAscending = true;
    private searchTerm = '';
    private classFilter = '';
    private routeFilter = '';
    private statusFilter = '';
    private loadState: 'loading' | 'error' | 'empty' | 'ready' = 'loading';
    private loadMessage = '';
    private searchTimeout: number | null = null;
    private listenersAttached = false;
    /** Current screen size for responsive rendering */
    private isMobile: boolean = false;
    /** Media query listener for screen size changes */
    private mediaQuery: MediaQueryList | null = null;
    /** Stable callback reference for media query registration and cleanup */
    private readonly mediaQueryChangeHandler = (event: MediaQueryListEvent): void => {
        this.handleScreenSizeChange(event);
    };

    constructor() {
        super();
        this.initializeMediaQuery();
    }

    /**
     * Lifecycle callback when component is added to DOM.
      * Initializes the component with template and event handlers.
      */
     connectedCallback() {
         super.connectedCallback();
         this.mediaQuery?.addEventListener('change', this.mediaQueryChangeHandler);
         this.checkScreenSize();
     }

    /**
     * Lifecycle callback when component is removed from DOM.
      * Cleans up event listeners to prevent memory leaks.
      */
     disconnectedCallback() {
         this.removeEventListeners();
         if (this.mediaQuery) {
             this.mediaQuery.removeEventListener('change', this.mediaQueryChangeHandler);
         }
         if (this.searchTimeout !== null) {
             window.clearTimeout(this.searchTimeout);
             this.searchTimeout = null;
         }
         super.disconnectedCallback();
     }

    /**
     * Receives one server page and the authorized, filtered database total.
     */
    setStudents(students: Student[], totalCount: number): void {
        this.students = [...students];
        this.totalCount = Math.max(0, totalCount);
        this.markForRender();
    }

    setLoadState(state: 'loading' | 'error' | 'empty' | 'ready', message = ''): void {
        this.loadState = state;
        this.loadMessage = message;
        this.markForRender();
    }

    protected performRender(): void {
        if (this.isMobile) this.renderCards();
        else this.renderFull();
    }

    private renderStateMessage(): string {
        if (this.loadState === 'loading' && this.students.length === 0) {
            return '<p class="student-list-message" role="status">Loading students…</p>';
        }
        if (this.loadState === 'error') {
            return `<p class="student-list-message error" role="alert">${escapeHtml(this.loadMessage || 'Could not load students.')}</p>`;
        }
        if (this.loadState === 'empty' || (this.loadState === 'ready' && this.totalCount === 0)) {
            return `<p class="student-list-message" role="status">${escapeHtml(this.loadMessage || 'No students found.')}</p>`;
        }
        return this.loadState === 'loading'
            ? '<p class="student-list-message" role="status">Updating student list…</p>'
            : '';
    }

    private renderControls(): string {
        return `
            <div class="table-header">
                <h2>Total Students: <span id="total-count">${this.totalCount}</span></h2>
                <div class="student-list-filters" role="search" aria-label="Filter students">
                    <label>
                        <span>Search name</span>
                        <input id="search-input" type="search" value="${escapeHtml(this.searchTerm)}"
                            placeholder="Search name or father's name" autocomplete="off">
                    </label>
                    <label>
                        <span>Class</span>
                        <input id="class-filter" type="text" value="${escapeHtml(this.classFilter)}"
                            placeholder="Class">
                    </label>
                    <label>
                        <span>Route</span>
                        <input id="route-filter" type="text" value="${escapeHtml(this.routeFilter)}"
                            placeholder="Route">
                    </label>
                    <label>
                        <span>Status</span>
                        <select id="status-filter">
                            <option value="">All statuses</option>
                            <option value="active" ${this.statusFilter === 'active' ? 'selected' : ''}>Active</option>
                            <option value="inactive" ${this.statusFilter === 'inactive' ? 'selected' : ''}>Inactive</option>
                        </select>
                    </label>
                    <button id="clear-search" type="button" class="student-table-clear-button">Clear</button>
                </div>
            </div>
            ${this.renderStateMessage()}
        `;
    }

    private renderPagination(): string {
        const page = Math.floor(this.currentSkip / this.pageSize) + 1;
        const pageCount = Math.max(1, Math.ceil(this.totalCount / this.pageSize));
        const first = this.totalCount === 0 ? 0 : this.currentSkip + 1;
        const last = Math.min(this.currentSkip + this.pageSize, this.totalCount);

        return `
            <nav class="student-pagination" aria-label="Student list pages">
                <span>Showing ${first}–${last} of ${this.totalCount}</span>
                <div>
                    <button type="button" id="previous-page" ${page <= 1 ? 'disabled' : ''}>Previous</button>
                    <span aria-live="polite">Page ${page} of ${pageCount}</span>
                    <button type="button" id="next-page" ${page >= pageCount ? 'disabled' : ''}>Next</button>
                </div>
            </nav>
        `;
    }

    private renderFull(): void {
        const shadow = this.shadowRoot!;
        shadow.innerHTML = `
            <link rel="stylesheet" href="/styles/components/student-table.css">
            <div class="table-container">
                ${this.renderControls()}
                ${this.students.length ? `
                    <table class="student-table" role="table" aria-label="Student records">
                        <thead>
                            <tr>
                                <th scope="col">Sr No</th>
                                <th scope="col">Status</th>
                                <th scope="col"><button class="sortable-header" data-column="route" aria-label="Sort by route">Route</button></th>
                                <th scope="col"><button class="sortable-header" data-column="name" aria-label="Sort by name">Name</button></th>
                                <th scope="col"><button class="sortable-header" data-column="father_name" aria-label="Sort by father's name">Father's Name</button></th>
                                <th scope="col"><button class="sortable-header" data-column="class" aria-label="Sort by class">Class</button></th>
                            </tr>
                        </thead>
                        <tbody>${this.renderTableRows()}</tbody>
                    </table>
                ` : ''}
                ${this.renderPagination()}
            </div>
        `;
        this.updateSortIndicators();
    }

    private renderCards(): void {
        const shadow = this.shadowRoot!;
        shadow.innerHTML = `
            <link rel="stylesheet" href="/styles/components/student-table.css">
            <div class="table-container">
                ${this.renderControls()}
                <div class="student-cards" id="student-cards" role="list" aria-label="Student records">
                    ${this.renderStudentCards()}
                </div>
                ${this.renderPagination()}
            </div>
        `;
    }


    private renderStudentCards(): string {
        if (!this.students.length) return '';
        return this.students.map(student => `
            <article class="student-card" data-student-id="${escapeHtml(student.id)}" role="listitem">
                <div class="card-header">
                    <div class="card-title">
                        <h3>${escapeHtml(student.name || 'N/A')}</h3>
                        <span class="status-indicator ${student.status === 'inactive' ? 'inactive' : 'active'}">
                            ${student.status === 'inactive' ? 'Inactive' : 'Active'}
                        </span>
                    </div>
                </div>
                <div class="card-body">
                    <p><span class="label">Father's Name:</span> ${escapeHtml(student.father_name || 'N/A')}</p>
                    <p><span class="label">Class:</span> ${escapeHtml(student.class || 'N/A')}</p>
                    <p><span class="label">Route:</span> ${escapeHtml(student.route || 'N/A')}</p>
                </div>
            </article>
        `).join('');
    }

    private renderTableRows(): string {
        return this.students.map((student, index) => `
            <tr class="student-row" data-student-id="${escapeHtml(student.id)}">
                <td>${this.currentSkip + index + 1}</td>
                <td><span class="status-indicator ${student.status === 'inactive' ? 'inactive' : 'active'}">
                    ${student.status === 'inactive' ? 'Inactive' : 'Active'}
                </span></td>
                <td>${escapeHtml(student.route || 'N/A')}</td>
                <td>${escapeHtml(student.name || 'N/A')}</td>
                <td>${escapeHtml(student.father_name || 'N/A')}</td>
                <td>${escapeHtml(student.class || 'N/A')}</td>
            </tr>
        `).join('');
    }

    protected setupEventListeners(): void {
        const shadow = this.shadowRoot;
        if (!shadow || this.listenersAttached) return;
        this.listenersAttached = true;

        const debounceQuery = (): void => {
            if (this.searchTimeout !== null) window.clearTimeout(this.searchTimeout);
            this.searchTimeout = window.setTimeout(() => {
                this.currentSkip = 0;
                this.emitListQuery();
                this.searchTimeout = null;
            }, 300);
        };

        shadow.addEventListener('input', (event: Event) => {
            const target = event.target as HTMLInputElement;
            if (target.id === 'search-input') this.searchTerm = target.value;
            else if (target.id === 'class-filter') this.classFilter = target.value;
            else if (target.id === 'route-filter') this.routeFilter = target.value;
            else return;
            debounceQuery();
        });

        shadow.addEventListener('change', (event: Event) => {
            const target = event.target as HTMLSelectElement;
            if (target.id !== 'status-filter') return;
            this.statusFilter = target.value;
            this.currentSkip = 0;
            this.emitListQuery();
        });

        shadow.addEventListener('click', (event: MouseEvent) => {
            const target = event.target as HTMLElement;

            if (target.closest('#clear-search')) {
                this.searchTerm = '';
                this.classFilter = '';
                this.routeFilter = '';
                this.statusFilter = '';
                this.currentSkip = 0;
                if (this.searchTimeout !== null) window.clearTimeout(this.searchTimeout);
                this.emitListQuery();
                this.markForRender();
                return;
            }

            if (target.closest('#previous-page')) {
                this.currentSkip = Math.max(0, this.currentSkip - this.pageSize);
                this.emitListQuery();
                return;
            }

            if (target.closest('#next-page')) {
                if (this.currentSkip + this.pageSize < this.totalCount) {
                    this.currentSkip += this.pageSize;
                    this.emitListQuery();
                }
                return;
            }

            const sortable = target.closest<HTMLElement>('.sortable-header');
            if (sortable?.dataset.column) {
                const column = sortable.dataset.column;
                if (this.sortColumn === column) this.sortAscending = !this.sortAscending;
                else {
                    this.sortColumn = column;
                    this.sortAscending = true;
                }
                this.currentSkip = 0;
                this.emitListQuery();
            }
        });
    }

    private emitListQuery(): void {
        this.dispatchEvent(new CustomEvent('student-list-query', {
            bubbles: true,
            composed: true,
            detail: {
                skip: this.currentSkip,
                limit: this.pageSize,
                q: this.searchTerm,
                class: this.classFilter,
                route: this.routeFilter,
                status: this.statusFilter,
                sort_by: this.sortColumn,
                sort_order: this.sortAscending ? 'asc' : 'desc'
            }
        }));
    }

    /**
     * Cleans up event listeners when component is removed from DOM.
     * Currently a no-op as shadow DOM handles cleanup automatically.
     */
    private removeEventListeners() {
        // Event listeners are automatically removed when element is disconnected
    }

    private updateSortIndicators(): void {
        if (!this.shadowRoot) return;
        this.shadowRoot.querySelectorAll('.sortable-header').forEach(header => {
            const column = (header as HTMLElement).dataset.column;
            header.classList.remove('sort-asc', 'sort-desc');
            if (column === this.sortColumn) {
                header.classList.add(this.sortAscending ? 'sort-asc' : 'sort-desc');
            }
        });
    }

    /**
     * Initializes media query listener for screen size changes.
     */
    private initializeMediaQuery() {
        this.mediaQuery = window.matchMedia('(max-width: 768px)');
        this.mediaQuery.addEventListener('change', this.mediaQueryChangeHandler);
    }

    /**
     * Checks current screen size and updates mobile state.
     */
    private checkScreenSize() {
        this.isMobile = this.mediaQuery?.matches ?? false;
        this.markForRender();
    }

    /**
     * Handles screen size changes and re-renders if needed.
     */
    private handleScreenSizeChange(e: MediaQueryListEvent) {
        this.isMobile = e.matches;
        this.markForRender();
    }
}

// Export for use in other modules
export { StudentTable };
export type { Student };