# ruff: noqa: E501

"""Embedded canonical decision and provenance schemas."""

import json

from jsonschema import Draft202012Validator, FormatChecker

DECISION_RECORD_SCHEMA = json.loads(r"""{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:prefetchguard:schema:decision-record:1.0.0",
  "title": "PrefetchGuard decision record",
  "description": "Privacy-minimized, language-neutral decision and optional outcome record. It contains metadata only.",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "decisionId",
    "occurredAt",
    "candidate",
    "policyContext",
    "decision"
  ],
  "properties": {
    "schemaVersion": {
      "const": "1.0.0"
    },
    "decisionId": {
      "$ref": "#/$defs/identifier"
    },
    "traceId": {
      "$ref": "#/$defs/identifier"
    },
    "parentDecisionId": {
      "$ref": "#/$defs/identifier"
    },
    "occurredAt": {
      "type": "string",
      "format": "date-time"
    },
    "candidate": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "candidateId",
        "predictor",
        "resourceCategory"
      ],
      "properties": {
        "candidateId": {
          "$ref": "#/$defs/identifier"
        },
        "predictor": {
          "type": "object",
          "additionalProperties": false,
          "required": [
            "name",
            "version"
          ],
          "properties": {
            "name": {
              "type": "string",
              "minLength": 1,
              "maxLength": 128
            },
            "version": {
              "type": "string",
              "minLength": 1,
              "maxLength": 64
            }
          }
        },
        "resourceCategory": {
          "type": "string",
          "pattern": "^[a-z][a-z0-9._-]{0,63}$"
        },
        "confidence": {
          "type": "number",
          "minimum": 0,
          "maximum": 1
        },
        "estimatedCosts": {
          "type": "array",
          "maxItems": 16,
          "items": {
            "$ref": "#/$defs/cost"
          }
        }
      }
    },
    "policyContext": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "policyId",
        "version",
        "sha256"
      ],
      "properties": {
        "policyId": {
          "$ref": "#/$defs/identifier"
        },
        "version": {
          "type": "string",
          "minLength": 1,
          "maxLength": 64
        },
        "sha256": {
          "type": "string",
          "pattern": "^[a-f0-9]{64}$"
        }
      }
    },
    "decision": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "result",
        "reasonCode",
        "matchedRuleIds"
      ],
      "properties": {
        "result": {
          "enum": [
            "allow",
            "deny",
            "defer"
          ]
        },
        "reasonCode": {
          "type": "string",
          "pattern": "^[a-z][a-z0-9_]{0,63}$"
        },
        "matchedRuleIds": {
          "type": "array",
          "maxItems": 128,
          "uniqueItems": true,
          "items": {
            "$ref": "#/$defs/identifier"
          }
        }
      }
    },
    "adapter": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "name",
        "version",
        "actionId"
      ],
      "properties": {
        "name": {
          "type": "string",
          "minLength": 1,
          "maxLength": 128
        },
        "version": {
          "type": "string",
          "minLength": 1,
          "maxLength": 64
        },
        "actionId": {
          "$ref": "#/$defs/identifier"
        }
      }
    },
    "outcome": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "status",
        "observedAt"
      ],
      "properties": {
        "status": {
          "enum": [
            "hit",
            "miss",
            "unused",
            "failed",
            "cancelled",
            "unknown"
          ]
        },
        "observedAt": {
          "type": "string",
          "format": "date-time"
        },
        "latencyMs": {
          "type": "number",
          "minimum": 0,
          "maximum": 3600000
        },
        "errorCode": {
          "type": "string",
          "pattern": "^[a-z][a-z0-9_]{0,63}$"
        }
      }
    }
  },
  "$defs": {
    "identifier": {
      "type": "string",
      "minLength": 1,
      "maxLength": 128,
      "pattern": "^[A-Za-z0-9][A-Za-z0-9._:-]*$"
    },
    "cost": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "resource",
        "amount",
        "unit"
      ],
      "properties": {
        "resource": {
          "enum": [
            "tokens",
            "cpu",
            "memory",
            "network",
            "money"
          ]
        },
        "amount": {
          "type": "number",
          "minimum": 0
        },
        "unit": {
          "enum": [
            "token",
            "cpu_millisecond",
            "byte",
            "microdollar"
          ]
        }
      },
      "allOf": [
        {
          "if": {
            "properties": {
              "resource": {
                "const": "tokens"
              }
            },
            "required": [
              "resource"
            ]
          },
          "then": {
            "properties": {
              "unit": {
                "const": "token"
              }
            }
          }
        },
        {
          "if": {
            "properties": {
              "resource": {
                "const": "cpu"
              }
            },
            "required": [
              "resource"
            ]
          },
          "then": {
            "properties": {
              "unit": {
                "const": "cpu_millisecond"
              }
            }
          }
        },
        {
          "if": {
            "properties": {
              "resource": {
                "enum": [
                  "memory",
                  "network"
                ]
              }
            },
            "required": [
              "resource"
            ]
          },
          "then": {
            "properties": {
              "unit": {
                "const": "byte"
              }
            }
          }
        },
        {
          "if": {
            "properties": {
              "resource": {
                "const": "money"
              }
            },
            "required": [
              "resource"
            ]
          },
          "then": {
            "properties": {
              "unit": {
                "const": "microdollar"
              }
            }
          }
        }
      ]
    }
  }
}""")
PROVENANCE_BUNDLE_SCHEMA = json.loads(r"""{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:prefetchguard:schema:provenance-bundle:1.0.0",
  "title": "PrefetchGuard provenance bundle",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "bundleId",
    "generatedAt",
    "completeness",
    "entities",
    "activities",
    "agents",
    "relations"
  ],
  "properties": {
    "schemaVersion": {
      "const": "1.0.0"
    },
    "bundleId": {
      "$ref": "#/$defs/id"
    },
    "generatedAt": {
      "type": "string",
      "format": "date-time"
    },
    "completeness": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "state",
        "missingElements"
      ],
      "properties": {
        "state": {
          "enum": [
            "complete",
            "awaiting_outcome",
            "partial"
          ]
        },
        "missingElements": {
          "type": "array",
          "uniqueItems": true,
          "items": {
            "enum": [
              "candidate",
              "decision",
              "policy",
              "adapter_action",
              "outcome",
              "agent",
              "relation"
            ]
          }
        }
      }
    },
    "entities": {
      "type": "array",
      "minItems": 1,
      "items": {
        "$ref": "#/$defs/entity"
      }
    },
    "activities": {
      "type": "array",
      "minItems": 1,
      "items": {
        "$ref": "#/$defs/activity"
      }
    },
    "agents": {
      "type": "array",
      "minItems": 1,
      "items": {
        "$ref": "#/$defs/agent"
      }
    },
    "relations": {
      "type": "array",
      "minItems": 1,
      "items": {
        "$ref": "#/$defs/relation"
      }
    }
  },
  "$defs": {
    "id": {
      "type": "string",
      "minLength": 1,
      "maxLength": 128,
      "pattern": "^[A-Za-z0-9][A-Za-z0-9._:-]*$"
    },
    "entity": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "id",
        "type",
        "createdAt"
      ],
      "properties": {
        "id": {
          "$ref": "#/$defs/id"
        },
        "type": {
          "enum": [
            "candidate",
            "decision",
            "policy",
            "adapter_action",
            "outcome",
            "resource_reference"
          ]
        },
        "createdAt": {
          "type": "string",
          "format": "date-time"
        },
        "attributes": {
          "type": "object",
          "additionalProperties": false,
          "properties": {
            "resourceCategory": {
              "type": "string",
              "maxLength": 64
            },
            "policyVersion": {
              "type": "string",
              "maxLength": 64
            },
            "decisionResult": {
              "enum": [
                "allow",
                "deny",
                "defer"
              ]
            },
            "reasonCode": {
              "type": "string",
              "pattern": "^[a-z][a-z0-9_]{0,63}$"
            },
            "outcomeStatus": {
              "enum": [
                "hit",
                "miss",
                "unused",
                "failed",
                "cancelled",
                "unknown"
              ]
            },
            "redacted": {
              "type": "boolean"
            },
            "referenceKind": {
              "enum": [
                "document",
                "record",
                "tool_resource",
                "other"
              ]
            }
          }
        }
      }
    },
    "activity": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "id",
        "type",
        "startedAt",
        "endedAt"
      ],
      "properties": {
        "id": {
          "$ref": "#/$defs/id"
        },
        "type": {
          "enum": [
            "policy_evaluation",
            "adapter_execution",
            "outcome_observation",
            "telemetry_export"
          ]
        },
        "startedAt": {
          "type": "string",
          "format": "date-time"
        },
        "endedAt": {
          "type": "string",
          "format": "date-time"
        }
      }
    },
    "agent": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "id",
        "type",
        "name",
        "version"
      ],
      "properties": {
        "id": {
          "$ref": "#/$defs/id"
        },
        "type": {
          "enum": [
            "predictor",
            "prefetchguard_sdk",
            "policy_engine",
            "adapter",
            "operator",
            "collector"
          ]
        },
        "name": {
          "type": "string",
          "minLength": 1,
          "maxLength": 128
        },
        "version": {
          "type": "string",
          "minLength": 1,
          "maxLength": 64
        }
      }
    },
    "relation": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "type",
        "from",
        "to"
      ],
      "properties": {
        "type": {
          "enum": [
            "used",
            "wasGeneratedBy",
            "wasAssociatedWith",
            "wasDerivedFrom",
            "wasInformedBy",
            "wasAttributedTo"
          ]
        },
        "from": {
          "$ref": "#/$defs/id"
        },
        "to": {
          "$ref": "#/$defs/id"
        }
      }
    }
  }
}""")
DECISION_VALIDATOR = Draft202012Validator(
    DECISION_RECORD_SCHEMA, format_checker=FormatChecker()
)
PROVENANCE_VALIDATOR = Draft202012Validator(
    PROVENANCE_BUNDLE_SCHEMA, format_checker=FormatChecker()
)
