BEGIN TRANSACTION;
LET $cp = type::record('rb_checkpoint', $scope);
LET $previous = SELECT * FROM ONLY $cp;
LET $batch_id = type::record('rb_batch', [$scope, $batch.sequence]);
LET $existing = SELECT * FROM ONLY $batch_id;
IF $existing != NONE {
    IF $existing.digest != $digest { THROW 'Conflicting batch digest'; };
} ELSE {
    IF $batch.sequence != ($previous.sequence ?? 0) + 1 { THROW 'Unexpected sequence'; };
    FOR $n IN $batch.nodes {
        LET $id = type::record('rb_node', [$scope, $n.uuid]);
        UPSERT $id MERGE { scope: $scope, source_uuid: $n.uuid, labels: $n.labels, properties: $n.properties };
    };
    FOR $e IN $batch.edges {
        LET $a = type::record('rb_node', [$scope, $e.source]);
        LET $b = type::record('rb_node', [$scope, $e.target]);
        LET $r = type::record('rb_edge', [$scope, $e.uuid]);
        LET $old = SELECT * FROM ONLY $r;
        IF $old = NONE {
            RELATE $a->$r->$b SET scope = $scope, predicate = $e.predicate, properties = $e.properties;
        } ELSE {
            IF $old.in != $a OR $old.out != $b { THROW 'Changed edge endpoints'; };
            UPDATE $r SET predicate = $e.predicate, properties = $e.properties;
        };
    };
    CREATE $batch_id CONTENT { digest: $digest, payload: $batch };
    UPSERT $cp CONTENT { sequence: $batch.sequence, digest: $digest };
};
COMMIT TRANSACTION;
