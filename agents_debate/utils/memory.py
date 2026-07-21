"""agents_memory Integration

Provides integration interface with agents_memory MCP server.
"""

import os
from typing import Optional, Dict, Any, List
from datetime import datetime


class MemoryClient:
    """agents_memory Client

    Interacts with agents_memory MCP server to store and retrieve debate-related memories.
    """

    def __init__(
        self,
        dsn: Optional[str] = None,
        api_key: Optional[str] = None,
        tenant: str = "default",
        user: str = "debate_system"
    ):
        """Initialize client

        Args:
            dsn: Database connection string
            api_key: API key
            tenant: Tenant name
            user: Username
        """
        self.dsn = dsn or os.getenv("AGENTS_MEMORY_DSN")
        self.api_key = api_key or os.getenv("AGENTS_MEMORY_API_KEY")
        self.tenant = tenant
        self.user = user
        self.investigation_id: Optional[str] = None
        self.enabled = bool(self.dsn and self.api_key)

        if self.enabled:
            try:
                import psycopg2
                self.conn = psycopg2.connect(self.dsn)
                self.cursor = self.conn.cursor()
            except ImportError:
                raise ImportError("Please install psycopg2: pip install psycopg2-binary")
            except Exception as e:
                print(f"Warning: Failed to connect to agents_memory: {e}")
                self.enabled = False
                self.conn = None
                self.cursor = None

    def start_investigation(self, topic: str) -> str:
        """Start a new investigation (debate session)

        Args:
            topic: Debate topic

        Returns:
            Investigation ID
        """
        if not self.enabled:
            return None

        try:
            import uuid

            investigation_id = str(uuid.uuid4())

            self.cursor.execute(
                """
                INSERT INTO agents_memory.investigations
                (id, tenant, user_id, title, started_at, status)
                VALUES (%s, %s, %s, %s, %s, 'active')
                RETURNING id
                """,
                (investigation_id, self.tenant, self.user, f"Debate: {topic}", datetime.utcnow())
            )

            self.conn.commit()
            self.investigation_id = investigation_id

            return investigation_id

        except Exception as e:
            print(f"Warning: Failed to start investigation: {e}")
            return None

    def record_finding(
        self,
        claim: str,
        agent_name: str,
        stance: str,
        evidence: Optional[str] = None,
        status: str = "claimed"
    ) -> bool:
        """Record an argument

        Args:
            claim: Argument content
            agent_name: Proposer
            stance: Stance
            evidence: Evidence (optional)
            status: Status (claimed, verified, disputed, ruled_out)

        Returns:
            Whether recording was successful
        """
        if not self.enabled or not self.investigation_id:
            return False

        try:
            import uuid

            finding_id = str(uuid.uuid4())

            self.cursor.execute(
                """
                INSERT INTO agents_memory.findings
                (id, investigation_id, claim, source, evidence, status, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (finding_id, self.investigation_id, claim,
                 f"{agent_name} ({stance})", evidence or "", status, datetime.utcnow())
            )

            self.conn.commit()
            return True

        except Exception as e:
            print(f"Warning: Failed to record finding: {e}")
            return False

    def record_claim_provenance(
        self,
        claim: str,
        source: str,
        source_type: str = "agent_argument",
        confidence: float = 1.0
    ) -> bool:
        """Record argument source

        Args:
            claim: Argument content
            source: Source description
            source_type: Source type
            confidence: Confidence level

        Returns:
            Whether successful
        """
        if not self.enabled or not self.investigation_id:
            return False

        try:
            # First find the corresponding finding
            self.cursor.execute(
                """
                SELECT id FROM agents_memory.findings
                WHERE investigation_id = %s AND claim = %s
                LIMIT 1
                """,
                (self.investigation_id, claim)
            )

            result = self.cursor.fetchone()

            if result:
                finding_id = result[0]

                self.cursor.execute(
                    """
                    INSERT INTO agents_memory.claim_provenance
                    (finding_id, source, source_type, confidence, recorded_at)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (finding_id, source, source_type, confidence, datetime.utcnow())
                )

                self.conn.commit()
                return True

            return False

        except Exception as e:
            print(f"Warning: Failed to record provenance: {e}")
            return False

    def recall_investigation(self, investigation_id: str) -> Dict[str, Any]:
        """Recall a previous investigation

        Args:
            investigation_id: Investigation ID

        Returns:
            Investigation summary dictionary
        """
        if not self.enabled:
            return {}

        try:
            self.cursor.execute(
                """
                SELECT title, started_at, status
                FROM agents_memory.investigations
                WHERE id = %s AND tenant = %s AND user_id = %s
                """,
                (investigation_id, self.tenant, self.user)
            )

            result = self.cursor.fetchone()

            if not result:
                return {"error": "Investigation does not exist"}

            title, started_at, status = result

            # Get all arguments
            self.cursor.execute(
                """
                SELECT claim, source, evidence, status
                FROM agents_memory.findings
                WHERE investigation_id = %s
                ORDER BY created_at
                """,
                (investigation_id,)
            )

            findings = []
            for row in self.cursor.fetchall():
                claim, source, evidence, status = row
                findings.append({
                    "claim": claim,
                    "source": source,
                    "evidence": evidence,
                    "status": status
                })

            return {
                "id": investigation_id,
                "title": title,
                "started_at": started_at.isoformat() if started_at else None,
                "status": status,
                "findings": findings
            }

        except Exception as e:
            return {"error": str(e)}

    def get_debate_summary(self) -> Dict[str, Any]:
        """Get current debate summary

        Returns:
            Debate summary dictionary containing all arguments and evidence
        """
        if not self.investigation_id:
            return {}

        return self.recall_investigation(self.investigation_id)

    def close_investigation(self, conclusion: Optional[str] = None) -> bool:
        """Close current investigation

        Args:
            conclusion: Final conclusion

        Returns:
            Whether closing was successful
        """
        if not self.enabled or not self.investigation_id:
            return False

        try:
            self.cursor.execute(
                """
                UPDATE agents_memory.investigations
                SET status = 'completed', concluded_at = %s
                WHERE id = %s
                """,
                (datetime.utcnow(), self.investigation_id)
            )

            # If conclusion exists, record as finding
            if conclusion:
                self.record_finding(
                    claim=conclusion,
                    agent_name="Judge",
                    stance="neutral",
                    status="conclusion"
                )

            self.conn.commit()
            return True

        except Exception as e:
            print(f"Warning: Failed to close investigation: {e}")
            return False

    def close(self):
        """Close connection"""
        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()


def create_memory_client(config: Dict[str, Any]) -> Optional[MemoryClient]:
    """Create memory client

    Args:
        config: Configuration dict, containing memory configuration

    Returns:
        MemoryClient instance or None
    """
    memory_config = config.get("memory", {})

    if not memory_config.get("enabled", False):
        return None

    return MemoryClient(
        dsn=memory_config.get("dsn"),
        api_key=memory_config.get("api_key"),
        tenant=memory_config.get("tenant", "default"),
        user=memory_config.get("user", "debate_system")
    )
