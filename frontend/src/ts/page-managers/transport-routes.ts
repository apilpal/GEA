// Transport route cards and rider list (TRN-1, issue #114), for the admin and the office clerk.
// Everything shown here comes from two server calls that read the database: GET /routes/summary (each route
// with its driver, active riders, monthly fee and expected monthly total) and GET /routes/{id} (the riders of
// one route: name, class and admission number only). Nothing is typed in or made up on this page.
// The expected total is riders x the route's monthly fee; what was collected is on the Fee collection page.
// All text from the server is added with textContent, never innerHTML. Money goes through formatRupees.
import { apiService } from '@/ts/services/api-service';
import { formatRupees } from '@/ts/services/money';

export interface RouteSummary {
    route_id: number;
    name: string;
    driver_id: number | null;
    driver_name: string;
    rider_count: number;
    monthly_fee: number;
    expected_monthly_total: number;
}
export interface RouteTotals { routes: number; riders: number; expected_monthly_total: number }
export interface Rider { id: number; name: string; admission_no: string | null; class_label: string }

const ROOT_ID = 'transport-routes-root';
const NOT_ALLOWED = 'Transport routes are for the admin and the office clerk.';

// A slow answer for an earlier route must never replace the route the person picked last.
let lastRiderRequest = 0;

/** "1 rider" / "3 riders". */
export function ridersText(count: number): string {
    return count === 1 ? '1 rider' : `${count} riders`;
}

function el<K extends keyof HTMLElementTagNameMap>(
    tag: K,
    props: Partial<Record<string, string>> = {},
    ...children: (Node | string)[]
): HTMLElementTagNameMap[K] {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(props)) {
        if (value === undefined) continue;
        if (key === 'text') node.textContent = value;
        else node.setAttribute(key, value);
    }
    for (const child of children) node.append(child);
    return node;
}

function message(root: HTMLElement, text: string): void {
    root.replaceChildren(el('h3', { class: 'an-title', text: 'Routes' }), el('p', { class: 'an-note', text }));
}

function table(headers: string[], rows: (Node | string)[][], label: string): HTMLElement {
    const head = el('tr', {}, ...headers.map(text => el('th', { scope: 'col', text })));
    const body = rows.map(cells => el('tr', {}, ...cells.map(cell => el('td', {}, cell))));
    return el('div', { class: 'an-scroll' },
        el('table', { class: 'an-table', 'aria-label': label }, el('thead', {}, head), el('tbody', {}, ...body)));
}

function chip(label: string, value: string): HTMLElement {
    return el('div', { class: 'an-chip' }, el('strong', { text: value }), el('span', { text: label }));
}

/** Shows the route cards: totals, then one row per route. Pressing a route name opens its riders. */
export function renderSummary(root: HTMLElement, routes: RouteSummary[], totals: RouteTotals): void {
    const riderPanel = el('div', { id: 'transport-riders', role: 'region', 'aria-label': 'Riders on the selected route' });
    const title = el('h3', { class: 'an-title', text: 'Routes' });
    if (routes.length === 0) {
        root.replaceChildren(title, el('p', { class: 'an-note', text: 'No transport routes have been added yet.' }));
        return;
    }
    const rows = routes.map(route => {
        const open = el('button', { type: 'button', class: 'an-link', text: route.name,
                                    'aria-label': `Show riders on ${route.name}` });
        open.addEventListener('click', () => { void loadRiders(route.route_id, riderPanel); });
        return [
            el('span', {}, open, el('div', { class: 'an-note', text: route.driver_name })),
            String(route.rider_count),
            formatRupees(route.monthly_fee),
            formatRupees(route.expected_monthly_total)
        ];
    });
    root.replaceChildren(
        title,
        el('p', { class: 'an-note', text: 'Fee is the route\'s monthly fee. Expected is riders × fee per month. What was collected is on the Fee collection page.' }),
        el('div', { class: 'an-chips' },
            chip('Routes', String(totals.routes)),
            chip('Riders', String(totals.riders)),
            chip('Expected per month', formatRupees(totals.expected_monthly_total))),
        table(['Route', 'Riders', 'Fee', 'Expected'], rows, 'Transport routes'),
        riderPanel
    );
}

/** Shows the riders of one route: name, class and admission number only. */
export function renderRiders(panel: HTMLElement, route: RouteSummary, riders: Rider[]): void {
    const close = el('button', { type: 'button', class: 'an-link', text: 'Close' });
    close.addEventListener('click', () => { lastRiderRequest += 1; panel.replaceChildren(); });
    const summary = `${route.driver_name} · ${ridersText(route.rider_count)} · ${formatRupees(route.expected_monthly_total)} expected per month`;
    const list = riders.length === 0
        ? el('p', { class: 'an-note', text: 'No active riders on this route.' })
        : table(['Name', 'Class', 'Admission no'],
                riders.map(rider => [rider.name, rider.class_label, rider.admission_no ?? '–']),
                `Riders on ${route.name}`);
    panel.replaceChildren(el('h3', { class: 'an-title', text: `Riders on ${route.name}` }),
                          el('p', { class: 'an-note', text: summary }), list, close);
}

async function loadRiders(routeId: number, panel: HTMLElement): Promise<void> {
    const request = ++lastRiderRequest;
    panel.replaceChildren(el('p', { class: 'an-note', text: 'Loading riders…' }));
    const response = await apiService.get<{ route: RouteSummary; riders: Rider[] }>(`/routes/${routeId}`);
    if (request !== lastRiderRequest) return;
    if (response.status === 403) {
        panel.replaceChildren(el('p', { class: 'an-note', text: NOT_ALLOWED }));
    } else if (response.error || !response.data) {
        panel.replaceChildren(el('p', { class: 'an-note', text: 'Could not load the riders. Please try again.' }));
    } else {
        renderRiders(panel, response.data.route, response.data.riders);
    }
}

/** Loads the route cards from the database. It never throws: a failure is shown as a note on the page. */
export async function loadRouteCards(): Promise<void> {
    const root = document.getElementById(ROOT_ID);
    if (!root) return;
    message(root, 'Loading routes…');
    const response = await apiService.get<{ routes: RouteSummary[]; totals: RouteTotals }>('/routes/summary');
    if (response.status === 403) {
        message(root, NOT_ALLOWED);
    } else if (response.error || !response.data) {
        message(root, 'Could not load the routes. Please try again.');
    } else {
        renderSummary(root, response.data.routes, response.data.totals);
    }
}
