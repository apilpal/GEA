import {
    createSelector,
    createParametricSelector,
    createStructuredSelector,
    createFirstTrueSelector,
    createArraySelector,
    createFilterSelector,
    createFindSelector,
    createSortSelector,
    createGroupBySelector,
    createCountSelector,
    createPaginationSelector,
    SelectorUtils,
    CommonSelectors
} from '../../src/ts/store/core/selectors';

describe('core selectors', () => {
    describe('createSelector', () => {
        it('supports array-style input selectors and memoizes results', () => {
            const calculate = jest.fn((value: number) => value * 2);
            const selector = createSelector(
                [(state: { value: number }) => state.value],
                calculate
            );

            expect(selector({ value: 4 })).toBe(8);
            expect(selector({ value: 4 })).toBe(8);
            expect(calculate).toHaveBeenCalledTimes(1);
        });

        it('supports variadic input selectors', () => {
            const selector = createSelector(
                (state: { first: number }) => state.first,
                (state: { second: number }) => state.second,
                (first: number, second: number) => first + second
            );

            expect(selector({ first: 3, second: 5 })).toBe(8);
        });

        it('clears its memoized cache', () => {
            const calculate = jest.fn((value: number) => value + 1);
            const selector = createSelector(
                [(state: { value: number }) => state.value],
                calculate
            );

            selector({ value: 2 });
            selector.clearCache();
            selector({ value: 2 });

            expect(calculate).toHaveBeenCalledTimes(2);
        });
    });

    describe('parametric and structured selectors', () => {
        it('selects using state and props and memoizes the result', () => {
            const calculate = jest.fn(
                (state: { value: number }, props: { multiplier: number }) =>
                    state.value * props.multiplier
            );
            const selector = createParametricSelector(
                [(state: { value: number }) => state.value],
                calculate
            );

            expect(selector({ value: 3 }, { multiplier: 4 })).toBe(12);
            expect(selector({ value: 3 }, { multiplier: 4 })).toBe(12);
            expect(calculate).toHaveBeenCalledTimes(1);
        });

        it('returns an object assembled from multiple selectors', () => {
            const selector = createStructuredSelector({
                name: (state: { name: string }) => state.name,
                age: (state: { age: number }) => state.age
            });

            expect(selector({ name: 'Asha', age: 12 })).toEqual({
                name: 'Asha',
                age: 12
            });
        });
    });

    describe('array selector helpers', () => {
        const state = {
            values: [5, 2, 8, 3],
            isEven: (value: number) => value % 2 === 0,
            compare: (a: number, b: number) => a - b
        };

        const values = (value: typeof state) => value.values;

        it('returns the first truthy selector result', () => {
            const selector = createFirstTrueSelector([
                () => 0,
                () => false,
                () => 'found',
                () => 'later'
            ]);

            expect(selector(state)).toBe('found');
        });

        it('collects results from multiple selectors', () => {
            const selector = createArraySelector([
                (value: typeof state) => value.values.length,
                (value: typeof state) => value.values[0]
            ]);

            expect(selector(state)).toEqual([4, 5]);
        });

        it('filters items', () => {
            const selector = createFilterSelector(
                values,
                (value: typeof state) => value.isEven
            );

            expect(selector(state)).toEqual([2, 8]);
        });

        it('finds the first matching item', () => {
            const selector = createFindSelector(
                values,
                (value: typeof state) => (item: number) => item > 5
            );

            expect(selector(state)).toBe(8);
        });

        it('sorts without mutating the original array', () => {
            const selector = createSortSelector(
                values,
                (value: typeof state) => value.compare
            );

            expect(selector(state)).toEqual([2, 3, 5, 8]);
            expect(state.values).toEqual([5, 2, 8, 3]);
        });

        it('groups items by a key', () => {
            const selector = createGroupBySelector(
                values,
                () => (value: number) => value % 2 === 0 ? 'even' : 'odd'
            );

            expect(selector(state)).toEqual({
                even: [2, 8],
                odd: [5, 3]
            });
        });

        it('counts matching items', () => {
            const selector = createCountSelector(
                values,
                (value: typeof state) => value.isEven
            );

            expect(selector(state)).toBe(2);
        });

        it('returns a paginated result', () => {
            const selector = createPaginationSelector(
                values,
                () => 2,
                () => 2
            );

            expect(selector(state)).toEqual({
                items: [8, 3],
                total: 4,
                page: 2,
                totalPages: 2
            });
        });
    });

    describe('selector utilities', () => {
        it('combines selectors', () => {
            const selector = SelectorUtils.combine({
                id: (state: { id: number }) => state.id,
                active: (state: { active: boolean }) => state.active
            });

            expect(selector({ id: 7, active: true })).toEqual({
                id: 7,
                active: true
            });
        });

        it('coalesces null and undefined values', () => {
            const selector = SelectorUtils.coalesce([
                () => null,
                () => undefined,
                () => 'available'
            ]);

            expect(selector({})).toBe('available');
        });

        it('maps a selector result', () => {
            const selector = SelectorUtils.map(
                (state: { value: number }) => state.value,
                value => value * 3
            );

            expect(selector({ value: 4 })).toBe(12);
        });

        it('filters a selector result', () => {
            const selector = SelectorUtils.filter(
                (state: { values: number[] }) => state.values,
                value => value > 2
            );

            expect(selector({ values: [1, 3, 5] })).toEqual([3, 5]);
        });

        it('uses a default for nullish results', () => {
            const selector = SelectorUtils.defaultTo(
                (state: { value: number | null }) => state.value,
                10
            );

            expect(selector({ value: null })).toBe(10);
            expect(selector({ value: 4 })).toBe(4);
        });
    });

    describe('common selectors', () => {
        it('detects loading and error states', () => {
            const loading = CommonSelectors.isLoading(
                (state: { loading: boolean }) => state.loading
            );
            const hasError = CommonSelectors.hasError(
                (state: { error: string | null }) => state.error
            );

            expect(loading({ loading: true })).toBe(true);
            expect(hasError({ error: 'failed' })).toBe(true);
            expect(hasError({ error: null })).toBe(false);
        });

        it('detects successful async state', () => {
            const selector = CommonSelectors.isSuccess(
                (state: { data: string | null }) => state.data,
                (state: { error: string | null }) => state.error
            );

            expect(selector({ data: 'ready', error: null })).toBe(true);
            expect(selector({ data: null, error: null })).toBe(false);
            expect(selector({ data: 'ready', error: 'failed' })).toBe(false);
        });

        it('selects entities by IDs', () => {
            const selector = CommonSelectors.getEntitiesByIds(
                (state: { entities: Record<string, string> }) => state.entities,
                (state: { ids: string[] }) => state.ids
            );

            expect(selector({
                entities: { a: 'Alpha', b: 'Beta' },
                ids: ['b', 'missing', 'a']
            })).toEqual(['Beta', 'Alpha']);
        });
    });
});
