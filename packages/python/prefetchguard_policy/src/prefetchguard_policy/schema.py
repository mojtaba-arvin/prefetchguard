"""Embedded canonical policy JSON Schema.

Generated from schemas/policy/policy-document.schema.json. The runtime uses
this embedded object and performs no filesystem or network reads.
"""

import json

POLICY_SCHEMA = json.loads(r"""{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:prefetchguard:schema:policy-document:1.0.0",
  "title": "PrefetchGuard policy document",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "policyId",
    "version",
    "defaultAction",
    "rules"
  ],
  "properties": {
    "schemaVersion": {
      "const": "1.0.0"
    },
    "policyId": {
      "$ref": "#/$defs/id"
    },
    "version": {
      "type": "string",
      "minLength": 1,
      "maxLength": 64
    },
    "defaultAction": {
      "enum": [
        "deny",
        "defer"
      ]
    },
    "denyList": {
      "type": "array",
      "maxItems": 1024,
      "uniqueItems": true,
      "items": {
        "$ref": "#/$defs/category"
      }
    },
    "rules": {
      "type": "array",
      "maxItems": 256,
      "items": {
        "$ref": "#/$defs/rule"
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
    "category": {
      "type": "string",
      "pattern": "^[a-z][a-z0-9._-]{0,63}$"
    },
    "rule": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "id",
        "priority",
        "enabled",
        "when",
        "then"
      ],
      "properties": {
        "id": {
          "$ref": "#/$defs/id"
        },
        "priority": {
          "type": "integer",
          "minimum": 0,
          "maximum": 65535
        },
        "enabled": {
          "type": "boolean"
        },
        "when": {
          "type": "object",
          "additionalProperties": false,
          "minProperties": 1,
          "properties": {
            "minConfidence": {
              "type": "number",
              "minimum": 0,
              "maximum": 1
            },
            "resourceCategories": {
              "type": "array",
              "minItems": 1,
              "maxItems": 256,
              "uniqueItems": true,
              "items": {
                "$ref": "#/$defs/category"
              }
            },
            "maxEstimatedCosts": {
              "type": "array",
              "minItems": 1,
              "maxItems": 16,
              "items": {
                "$ref": "#/$defs/costLimit"
              }
            },
            "dataSaverMode": {
              "type": "boolean"
            },
            "maxCandidateAgeMs": {
              "type": "number",
              "minimum": 0,
              "maximum": 31536000000
            },
            "minRemainingTtlMs": {
              "type": "number",
              "minimum": 0,
              "maximum": 31536000000
            }
          }
        },
        "then": {
          "type": "object",
          "additionalProperties": false,
          "required": [
            "result",
            "reasonCode"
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
            }
          }
        }
      }
    },
    "costLimit": {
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
