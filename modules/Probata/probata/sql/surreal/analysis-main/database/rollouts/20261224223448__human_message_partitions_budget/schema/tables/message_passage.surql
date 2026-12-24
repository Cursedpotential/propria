DEFINE FIELD OVERWRITE partition_start ON message_passage TYPE datetime;
DEFINE FIELD OVERWRITE active ON message_passage TYPE bool DEFAULT false;
DEFINE INDEX OVERWRITE message_passage_partition ON message_passage FIELDS thread_ref, partition_start;
