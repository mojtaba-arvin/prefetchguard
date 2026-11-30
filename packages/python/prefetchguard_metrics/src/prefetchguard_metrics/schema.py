# ruff: noqa: E501

"""Embedded canonical decision-record schema for metric event validation."""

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
DECISION_RECORD_VALIDATOR = Draft202012Validator(
    DECISION_RECORD_SCHEMA, format_checker=FormatChecker()
)
