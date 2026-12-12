-- Seed the 18 canonical Reference definitions from 2026-11-23-04-reference-existing-episode-definitions.surql.
-- TASK-310 retains each pack definition and its Git provenance at revision 1.
-- Reference lives in analysis/main under the December 2 one-database ruling.
-- reference_revision identifies the current canonical definition and its initial ref_rev.
-- 2026-11-24 (Matt 23:48): definitions that name a motive, a pattern or a judgement are the later pass,
--   kind broader_hypothesis: love bombing, deceit, DARVO-like, reality destabilisation, commitment/withdrawal cycle,
--   triangulation. The plain ones stay descriptive_category. Only `kind` changed; the pack text is verbatim.
-- 2026-11-25 (Matt 2026-11-24 23:57, "yea add"): six plain first-pass definitions added from pack 0.4.0:
--   affection or reassurance, refusal, demand or condition on access, denial or changed account, promise, logistics.
USE NS analysis DB main;
BEGIN TRANSACTION;
LET $definition = type::record('behavior_definition', ['ep_love_bombing', '0.3.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "broader_hypothesis",
    name: "episode: love bombing",
    description: "ADMIT  intense affection, gifts or promises, out of proportion and shortly before or after conflict\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["intense affection, gifts or promises, out of proportion and shortly before or after conflict"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.3.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_love_bombing","revision_id":"543796da2fbf107db0f9807de183984bd7748e5f"}
  };
};

LET $definition = type::record('behavior_definition', ['ep_deceit', '0.3.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "broader_hypothesis",
    name: "episode: deceit",
    description: "ADMIT  a statement in the episode that another source in the record contradicts\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["a statement in the episode that another source in the record contradicts"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.3.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_deceit","revision_id":"543796da2fbf107db0f9807de183984bd7748e5f"}
  };
};

LET $definition = type::record('behavior_definition', ['ep_parental_blocking', '0.3.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "descriptive_category",
    name: "episode: parental blocking",
    description: "ADMIT  a parent's contact with or information about a child is refused, delayed or cut off\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["a parent's contact with or information about a child is refused, delayed or cut off"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.3.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_parental_blocking","revision_id":"543796da2fbf107db0f9807de183984bd7748e5f"}
  };
};

LET $definition = type::record('behavior_definition', ['ep_conflict', '0.3.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "descriptive_category",
    name: "episode: conflict",
    description: "ADMIT  an open disagreement or argument, with no judgment of fault; name every party\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["an open disagreement or argument, with no judgment of fault; name every party"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.3.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_conflict","revision_id":"543796da2fbf107db0f9807de183984bd7748e5f"}
  };
};

LET $definition = type::record('behavior_definition', ['ep_darvo_like', '0.3.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "broader_hypothesis",
    name: "episode: DARVO-like",
    description: "ADMIT  deny, attack, reverse victim and offender within one exchange\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["deny, attack, reverse victim and offender within one exchange"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.3.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_darvo_like","revision_id":"543796da2fbf107db0f9807de183984bd7748e5f"}
  };
};

LET $definition = type::record('behavior_definition', ['ep_reality_destabilization', '0.3.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "broader_hypothesis",
    name: "episode: reality destabilisation",
    description: "ADMIT  disputing the other person's memory or perception of a shared event\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["disputing the other person's memory or perception of a shared event"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.3.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_reality_destabilization","revision_id":"543796da2fbf107db0f9807de183984bd7748e5f"}
  };
};

LET $definition = type::record('behavior_definition', ['ep_commitment_withdrawal_cycle', '0.3.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "broader_hypothesis",
    name: "episode: commitment/withdrawal cycle",
    description: "ADMIT  repeated commitment followed by withdrawal across linked episodes\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["repeated commitment followed by withdrawal across linked episodes"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.3.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_commitment_withdrawal_cycle","revision_id":"543796da2fbf107db0f9807de183984bd7748e5f"}
  };
};

LET $definition = type::record('behavior_definition', ['ep_communication_restriction', '0.3.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "descriptive_category",
    name: "episode: communication restriction",
    description: "ADMIT  blocking, silence or channel restriction used in the episode\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["blocking, silence or channel restriction used in the episode"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.3.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_communication_restriction","revision_id":"543796da2fbf107db0f9807de183984bd7748e5f"}
  };
};

LET $definition = type::record('behavior_definition', ['ep_cooperation', '0.3.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "descriptive_category",
    name: "episode: cooperation",
    description: "ADMIT  information shared, flexibility, an agreement kept\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["information shared, flexibility, an agreement kept"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.3.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_cooperation","revision_id":"543796da2fbf107db0f9807de183984bd7748e5f"}
  };
};

LET $definition = type::record('behavior_definition', ['ep_repair', '0.3.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "descriptive_category",
    name: "episode: repair",
    description: "ADMIT  an apology, an acknowledgement, a correction or a return to an agreement after conflict\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["an apology, an acknowledgement, a correction or a return to an agreement after conflict"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.3.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_repair","revision_id":"543796da2fbf107db0f9807de183984bd7748e5f"}
  };
};

LET $definition = type::record('behavior_definition', ['ep_triangulation', '0.3.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "broader_hypothesis",
    name: "episode: triangulation",
    description: "ADMIT  a third person brought in to pressure or relay\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["a third person brought in to pressure or relay"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.3.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_triangulation","revision_id":"543796da2fbf107db0f9807de183984bd7748e5f"}
  };
};

LET $definition = type::record('behavior_definition', ['ep_threat', '0.3.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "descriptive_category",
    name: "episode: threat",
    description: "ADMIT  an explicit threat (legal, custody, financial, physical)\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["an explicit threat (legal, custody, financial, physical)"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.3.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_threat","revision_id":"543796da2fbf107db0f9807de183984bd7748e5f"}
  };
};

LET $definition = type::record('behavior_definition', ['ep_affection', '0.4.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "descriptive_category",
    name: "episode: affection or reassurance",
    description: "ADMIT  affectionate, caring, reassuring or appreciative words, gifts or gestures, with no judgment of sincerity; name who expressed it and to whom\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["affectionate, caring, reassuring or appreciative words, gifts or gestures, with no judgment of sincerity; name who expressed it and to whom"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.4.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_affection","revision_id":"ebfb36df0cfa20e36fee4e91513bcca6e9224083"}
  };
};

LET $definition = type::record('behavior_definition', ['ep_refusal', '0.4.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "descriptive_category",
    name: "episode: refusal",
    description: "ADMIT  a request, proposal or plan is declined or not agreed to, with no judgment of whether the refusal was justified; name who refused what\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["a request, proposal or plan is declined or not agreed to, with no judgment of whether the refusal was justified; name who refused what"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.4.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_refusal","revision_id":"ebfb36df0cfa20e36fee4e91513bcca6e9224083"}
  };
};

LET $definition = type::record('behavior_definition', ['ep_demand_condition', '0.4.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "descriptive_category",
    name: "episode: demand or condition on access",
    description: "ADMIT  a demand, or a condition placed on access to a child, a meeting, money, property or information (\"if you do X, then Y\"), with no judgment of motive; name who set it and what it was\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["a demand, or a condition placed on access to a child, a meeting, money, property or information (\"if you do X, then Y\"), with no judgment of motive; name who set it and what it was"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.4.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_demand_condition","revision_id":"ebfb36df0cfa20e36fee4e91513bcca6e9224083"}
  };
};

LET $definition = type::record('behavior_definition', ['ep_denial_changed_account', '0.4.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "descriptive_category",
    name: "episode: denial or changed account",
    description: "ADMIT  a party denies saying or doing something, or gives an account that differs from an earlier one in the record, with no judgment of which is true; quote both versions when both are present\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["a party denies saying or doing something, or gives an account that differs from an earlier one in the record, with no judgment of which is true; quote both versions when both are present"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.4.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_denial_changed_account","revision_id":"ebfb36df0cfa20e36fee4e91513bcca6e9224083"}
  };
};

LET $definition = type::record('behavior_definition', ['ep_promise', '0.4.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "descriptive_category",
    name: "episode: promise about the future",
    description: "ADMIT  a commitment or promise about future conduct, a plan or a change, with no judgment of whether it was kept; name who promised what and any stated time\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["a commitment or promise about future conduct, a plan or a change, with no judgment of whether it was kept; name who promised what and any stated time"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.4.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_promise","revision_id":"ebfb36df0cfa20e36fee4e91513bcca6e9224083"}
  };
};

LET $definition = type::record('behavior_definition', ['ep_logistics', '0.4.0']);
IF (SELECT VALUE id FROM ONLY $definition) = NONE {
  CREATE ONLY $definition CONTENT {
    kind: "descriptive_category",
    name: "episode: logistics",
    description: "ADMIT  practical arrangements: schedules, exchanges, pickups, times, places, payments, appointments, with no conflict or judgment; name the arrangement and the parties\nTYPE   episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person\nVALUE  json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}\nNOT FOR labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker.",
    inclusion_criteria: ["practical arrangements: schedules, exchanges, pickups, times, places, payments, appointments, with no conflict or judgment; name the arrangement and the parties"],
    exclusion_criteria: ["labelling a person as a type, inferring intent, motive, diagnosis or personality, or anything an AI assistant said about someone. Apply the definition identically to every party, including the speaker."],
    examples: [],
    scope: "episode-level behaviour HYPOTHESIS about one interaction or a short run of turns; never a property of a person",
    evaluation_notes: ["json {episode, parties:[{name, did}], trigger_quote, counter_reading, review_state:'hypothesis'}"],
    status: "draft",
    ref_rev: 1,
    reference_revision: { namespace: "analysis", database: "main", item_id: type::string($definition), revision_id: "1" },
    source_pack_id: "ai_chat",
    source_pack_version: "0.4.0",
    source_definition_ref: {"namespace":"git","database":"Propria","item_id":"modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json#ep_logistics","revision_id":"ebfb36df0cfa20e36fee4e91513bcca6e9224083"}
  };
};

COMMIT TRANSACTION;
