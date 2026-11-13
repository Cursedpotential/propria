-- Geo Data contextual multi-kind read. Function-only: applying this never rebuilds geo_event.
-- Inputs share fn::geo_query filters; non-visit records cannot truthfully inherit visit home/place labels.
-- Every returned row and effective_scope disclose whether it is an exact visit or same-day context.
-- Byline: Codex, 2026-11-13. Target: existing analysis/geo; requires 0010, 0015, 0017.

USE NS analysis DB geo;

DEFINE FUNCTION OVERWRITE fn::geo_scoped_events($src: record<geo_source>, $scope: object) {
    LET $from = <datetime> ($scope.from ?? $src.first_start ?? d'2000-01-01T00:00:00Z');
    LET $to = <datetime> ($scope.to ?? (($src.last_end ?? time::now()) + 1d));
    LET $limit = $scope.limit ?? 2000;
    LET $filtered = ($scope.home != NONE AND $scope.home != 'any')
        OR array::len($scope.loc_keys ?? []) > 0 OR $scope.near != NONE
        OR array::len($scope.weekdays ?? []) > 0 OR array::len($scope.types ?? []) > 0
        OR $scope.hour_from != NONE OR $scope.hour_to != NONE
        OR $scope.min_s != NONE OR $scope.max_s != NONE
        OR $scope.overnight_only = true OR $scope.late_only = true OR $scope.night_event_only = true
        OR $scope.late_start_only = true OR $scope.overnight_home_only = true OR $scope.home_unknown_only = true;
    -- The query's row limit is for presentation, never for deciding which context days exist.
    LET $selected = IF $filtered THEN fn::geo_query($src, object::extend($scope, { limit: 50000, include_locations: false })) ELSE NONE END;
    IF $filtered AND $selected.truncated = true {
        THROW 'Scoped event matching exceeded 50000 visits; narrow the date window';
    };
    LET $ids = $selected.rows.id ?? [];
    LET $days = array::distinct(array::map($selected.rows ?? [], |$v| string::slice($v.start_et, 0, 10)));
    LET $rows = SELECT * OMIT source FROM geo_event
        WHERE source = $src AND start_utc >= $from AND start_utc < $to
          AND (array::len($scope.kinds ?? []) = 0 OR kind IN $scope.kinds)
          AND (!$filtered OR (IF kind = 'visit' AND (level ?? 0) = 0 THEN ref IN $ids ELSE date_local IN $days END))
        ORDER BY id;
    RETURN {
        rows: array::map(array::slice($rows, 0, $limit), |$e| object::extend($e, {
            scope_match: IF !$filtered THEN 'time_window'
                ELSE IF $e.kind = 'visit' AND ($e.level ?? 0) = 0 THEN 'matching_visit'
                ELSE 'same_day_context' END
        })),
        total: array::len($rows), truncated: array::len($rows) > $limit,
        effective_scope: {
            requested: $scope,
            matching: IF $filtered THEN 'top_level_visits_exact_other_events_same_eastern_day_context' ELSE 'event_time_window' END,
            exact_top_level_visits: IF $filtered THEN $selected.total_visits ELSE NONE END,
            context_days: IF $filtered THEN array::len($days) ELSE NONE END
        }
    };
} COMMENT 'Read-only multi-kind events for a scope: exact matching top-level visits, with nested visits and other event kinds as explicitly labelled same-Eastern-day context. Returns rows, total, truncation and effective scope; no event rebuild';
