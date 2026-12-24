DEFINE FIELD OVERWRITE embedding_dim ON message_passage TYPE int ASSERT $value = 1024;
DEFINE INDEX OVERWRITE message_passage_vector ON message_passage FIELDS embedding HNSW DIMENSION 1024 DIST COSINE TYPE F32;
