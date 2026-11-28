// Generated from /openapi.json by `pnpm gen:api` (web/scripts/check-api.mjs). Do not edit.
export interface paths {
    "/ad/v1/auth/session": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sign in with email and password; opens an 8-hour session. */
        post: operations["auth_login"];
        /** Sign out: end this session. */
        delete: operations["auth_logout"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show who this credential belongs to. */
        get: operations["auth_whoami"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/auth/password-reset": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Mail a link that sets a new password. */
        post: operations["auth_reset_request"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/auth/magic-link": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Mail a sign-in link. */
        post: operations["auth_magic_request"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/auth/password": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Set the first password from a mailed invite link. */
        post: operations["auth_password_set"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/auth/password-reset/confirm": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Set a new password from a mailed link and sign in. */
        post: operations["auth_reset_confirm"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/auth/magic-link/redeem": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sign in with a mailed sign-in link. */
        post: operations["auth_magic_redeem"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/workspaces": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List the workspaces you can use. */
        get: operations["workspaces_list"];
        put?: never;
        /** Create a team workspace; you become its owner. */
        post: operations["workspaces_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/members": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List the members of a team workspace. */
        get: operations["members_list"];
        put?: never;
        /** Add a person by email or account id (owner only). */
        post: operations["members_add"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/members/{user_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Remove a member from a team workspace (owner only), or leave it: any member may give their own id. */
        delete: operations["members_remove"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/invites": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List the open invites of a team workspace. */
        get: operations["invites_list"];
        put?: never;
        /** Invite a person by email or account id (owner only). */
        post: operations["invites_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/invites": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List the pending team invites sent to you. */
        get: operations["invites_mine"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/invites/{invite_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Withdraw an open invite (owner only). */
        delete: operations["invites_revoke"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/invites/{invite_id}/accept": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Accept an invite and join its team. */
        post: operations["invites_accept"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/keys": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List your access keys (never their secret). */
        get: operations["keys_list"];
        put?: never;
        /** Create an access key; asks for your password every time. */
        post: operations["keys_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/keys/{key_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Revoke one of your access keys. */
        delete: operations["keys_revoke"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/debates": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List the debates of a workspace, newest first. */
        get: operations["debates_list"];
        put?: never;
        /** Create a debate as a draft: topic, seats and settings. */
        post: operations["debates_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/debates/{debate_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show one debate: its settings, seats and status, and what it waits for while queued. */
        get: operations["debates_get"];
        put?: never;
        post?: never;
        /** Delete a debate that is not running. */
        delete: operations["debates_delete"];
        options?: never;
        head?: never;
        /** Change a draft debate; only the fields sent change. */
        patch: operations["debates_update"];
        trace?: never;
    };
    "/ad/v1/w/{ws}/debates/{debate_id}/start": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Start a draft debate: it joins the queue and a runner takes it. */
        post: operations["debates_start"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/debates/{debate_id}/pause": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Pause a debate at the next turn boundary (host only). */
        post: operations["debates_pause"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/debates/{debate_id}/resume": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Resume a paused debate (host only). */
        post: operations["debates_resume"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/debates/{debate_id}/stop": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Stop a debate for good; the speech in progress is discarded (host only). */
        post: operations["debates_stop"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/debates/{debate_id}/interventions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Say something to the debaters; the next speaker gets it with your name. */
        post: operations["interventions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/debates/{debate_id}/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List the stored events of one debate in order; wait_s waits up to 25 seconds for the next one. */
        get: operations["events_list"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/debates/{debate_id}/seats/{seat_id}/assignee": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Take a free human seat, or as host give it to a member or free it. */
        put: operations["seats_assign"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/turns/next": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Take your seat's next turn: its instruction and a one-turn token; wait_s waits up to 25 seconds. */
        post: operations["turns_next"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/turns/{turn_id}/speech": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Answer a turn you took with your speech; a turn is answered once. */
        post: operations["turns_submit"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/turns/{turn_id}/decline": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Decline a turn you took; it counts as a failed speech for the seat. */
        post: operations["turns_decline"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/agents": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List the registered agents of a workspace. */
        get: operations["agents_list"];
        put?: never;
        /** Register an agent: kind connected, an agent CLI on your own machine; kind a2a, a remote A2A 1.0 server (workspace owners). */
        post: operations["agents_register"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/agents/{agent_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show one registered agent, by id or name. */
        get: operations["agents_get"];
        put?: never;
        post?: never;
        /** Remove a registered agent and its seat tokens. */
        delete: operations["agents_remove"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/agents/{agent_id}/check": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Check a remote a2a agent: fetch its card again and send it one probe turn. */
        post: operations["agents_check"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/agents/{agent_id}/tokens": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List an agent's seat tokens (never the token itself). */
        get: operations["seat_tokens_list"];
        put?: never;
        /** Make a seat token for an agent; it is shown once and opens only its turns. */
        post: operations["seat_tokens_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/agents/{agent_id}/tokens/{token_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Revoke one of an agent's seat tokens. */
        delete: operations["seat_tokens_revoke"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/debates/{debate_id}/result": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show the result of an ended debate. */
        get: operations["result_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/debates/{debate_id}/ledger": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show the claim ledger of a debate: claims, replies, questions and blind spots. */
        get: operations["ledger_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/debates/{debate_id}/memory-publication": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Publish an ended debate to the workspace's memory, as its host, with your own credential. */
        post: operations["memory_publish"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/doctor": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Check the sign-in service, the debate store and its row security. */
        get: operations["system_doctor"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/bridges/feishu/bindings/{external_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Bind a Feishu sender to an account of this workspace, for one bridge account (owner only). */
        put: operations["bridges_bind"];
        post?: never;
        /** Remove the binding of one Feishu sender (owner only). */
        delete: operations["bridges_unbind"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ad/v1/w/{ws}/bridges/feishu/bindings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List which Feishu senders a bridge may speak for, and as whom (owner only). */
        get: operations["bridges_list"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** AccountBody */
        AccountBody: {
            /** User */
            user: string;
            /**
             * Role
             * @default member
             * @enum {string}
             */
            role: "owner" | "member";
        };
        /** Actor */
        Actor: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "system" | "runner" | "seat" | "user";
            /** Id */
            id: string | null;
        };
        /** Agent */
        Agent: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Kind */
            kind: string;
            /** Owner User Id */
            owner_user_id: string;
            /** Status */
            status: string;
            /** Last Seen At */
            last_seen_at: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Last Error Code */
            last_error_code?: string | null;
            /** Card Url */
            card_url?: string | null;
            /** Interface Url */
            interface_url?: string | null;
            /** Card Sha256 */
            card_sha256?: string | null;
        };
        /** AgentRequestBody */
        AgentRequestBody: {
            /** Name */
            name: string;
            /**
             * Kind
             * @default connected
             * @enum {string}
             */
            kind: "connected" | "a2a";
            /** Card Url */
            card_url?: string | null;
            /** Credential */
            credential?: string | null;
        };
        /** Agents */
        Agents: {
            /** Items */
            items: components["schemas"]["Agent"][];
            /** Next Cursor */
            next_cursor: string | null;
        };
        /**
         * AmBody
         * @description AM's answer, passed on as it came.
         */
        AmBody: {
            [key: string]: unknown;
        };
        /** Answered */
        Answered: {
            /**
             * Turn Id
             * Format: uuid
             */
            turn_id: string;
            /**
             * Status
             * @constant
             */
            status: "submitted";
        };
        /** AssignRequestBody */
        AssignRequestBody: {
            /** User Id */
            user_id?: string | null;
            /**
             * Release
             * @default false
             */
            release: boolean;
        };
        /** BindRequestBody */
        BindRequestBody: {
            /** User Id */
            user_id: string;
            /** Bridge User Id */
            bridge_user_id: string;
            /** Name */
            name?: string | null;
        };
        /** Binding */
        Binding: {
            /** Channel */
            channel: string;
            /** External Id */
            external_id: string;
            /** User Id */
            user_id: string;
            /** Bridge User Id */
            bridge_user_id: string;
            /** Display Name */
            display_name: string;
            /** Created By */
            created_by: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** Bindings */
        Bindings: {
            /** Items */
            items: components["schemas"]["Binding"][];
        };
        /** BlindSpot */
        BlindSpot: {
            /** Source */
            source: string;
            /** Text */
            text: string;
            /** Basis */
            basis: string[];
        };
        /**
         * BridgeStatus
         * @description Chat bridge capability by channel and mode, and nothing about the bridge's settings: the
         *     debate server never holds them (design 50 section 3.3), so it cannot say whether they are
         *     present. Whether a bridge is running is the bridge's to tell (ruling needed, 35 B10).
         */
        BridgeStatus: {
            /** Channels */
            channels: string[];
            /** Mode */
            mode: string;
        };
        /**
         * CardChanged
         * @description ``details`` of ``AGENT_NOT_VERIFIED`` when a check finds a card changed since it was
         *     pinned: the card as it was pinned, the card served now, and the fields that differ.
         */
        CardChanged: {
            /**
             * Reason
             * @default card_changed
             * @constant
             */
            reason: "card_changed";
            pinned: components["schemas"]["CardFacts"];
            changed: components["schemas"]["CardFacts"];
            /** Differs */
            differs: ("name" | "description" | "url" | "skills" | "capabilities")[];
        };
        /** CardChangedEnvelope */
        CardChangedEnvelope: {
            error: components["schemas"]["CardChangedError"];
        };
        /** CardChangedError */
        CardChangedError: {
            /** Code */
            code: string;
            /** Message */
            message: string;
            /** Message Zh */
            message_zh: string;
            /** Request Id */
            request_id: string | null;
            details: components["schemas"]["CardChanged"];
        };
        /**
         * CardFacts
         * @description What a person compares before trusting a card: five fields of an Agent Card, each bounded
         *     and none a credential. ``url`` is where its turns go, without user information, query or
         *     fragment; ``capabilities`` names what the card's ``capabilities`` says the agent has.
         */
        CardFacts: {
            /** Name */
            name: string;
            /** Description */
            description: string;
            /** Url */
            url: string;
            /** Skills */
            skills: components["schemas"]["CardSkill"][];
            /** Capabilities */
            capabilities: string[];
        };
        /** CardSkill */
        CardSkill: {
            /** Id */
            id: string;
            /** Name */
            name: string;
            /** Description */
            description: string;
        };
        /**
         * Carried
         * @description An item a follow-up carried from its parent: open there, as its publication wrote it (B8).
         *
         *     ``own_state`` is how the follow-up's own claim or question of the same words ended, and
         *     ``own_label`` its label there (I-039). Labels are the hub's, per debate (``protocol/ledger.py``),
         *     so the follow-up's item of the carried label is another statement unless its words are the
         *     same: an item is found by its words (``carried.own_state``). ``not_examined`` and no label
         *     when this debate took up none.
         */
        Carried: {
            /**
             * From Debate Id
             * Format: uuid
             */
            from_debate_id: string;
            /** Label */
            label: string;
            /** State */
            state: string;
            /** Text */
            text: string;
            /**
             * Own State
             * @default not_examined
             */
            own_state: string;
            /** Own Label */
            own_label?: string | null;
        };
        /** Cause */
        Cause: {
            /** By */
            by: string;
            /** Round */
            round: number;
            /** Text */
            text: string;
        };
        /** Check */
        Check: {
            /** Name */
            name: string;
            /** Ok */
            ok: boolean;
            /** Cause */
            cause?: string | null;
        };
        /** CheckRequestBody */
        CheckRequestBody: {
            /**
             * Accept Card
             * @default false
             */
            accept_card: boolean;
        };
        /** Claim */
        Claim: {
            /** Label */
            label: string;
            /**
             * Seat Id
             * Format: uuid
             */
            seat_id: string;
            /** Round */
            round: number;
            /** Text */
            text: string;
            /** Evidence */
            evidence: {
                [key: string]: unknown;
            }[];
            /** Status */
            status: string;
            /** Replies */
            replies: components["schemas"]["Reply"][];
        };
        /** ClaimItem */
        ClaimItem: {
            /** Label */
            label: string;
            /** Seat */
            seat: string;
            /** Round */
            round: number;
            /** Text */
            text: string;
            /** Evidence */
            evidence: string[];
            /** Replies */
            replies: components["schemas"]["ReplyItem"][];
            /** Conceded Round */
            conceded_round?: number | null;
            cause?: components["schemas"]["Cause"] | null;
        };
        /** ControlRequestBody */
        ControlRequestBody: {
            /**
             * Note
             * @default
             */
            note: string;
            /** Idempotency Key */
            idempotency_key?: string | null;
        };
        /** CreateRequestBody */
        CreateRequestBody: {
            /** Topic */
            topic: string;
            /**
             * Title
             * @default
             */
            title: string;
            /**
             * Brief
             * @default
             */
            brief: string;
            /** Language */
            language?: ("en" | "zh") | null;
            /** Seats */
            seats: components["schemas"]["Seat-Input"][];
            config?: components["schemas"]["Settings"];
            /**
             * Start
             * @default false
             */
            start: boolean;
            /** Idempotency Key */
            idempotency_key?: string | null;
            /** From Debate Id */
            from_debate_id?: string | null;
        };
        /** Debate */
        Debate: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Title */
            title: string;
            /** Topic */
            topic: string;
            /** Language */
            language: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "draft" | "queued" | "running" | "paused" | "completed" | "stopped" | "failed";
            /** Status Reason */
            status_reason: string | null;
            /** Created By */
            created_by: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Ended At */
            ended_at: string | null;
            /** Round */
            round: number;
            /** Rounds */
            rounds: number;
            /** Seats By Kind */
            seats_by_kind: {
                [key: string]: number;
            };
            /**
             * Imported
             * @default false
             */
            imported: boolean;
            /** From Debate Id */
            from_debate_id?: string | null;
            /** Workspace Id */
            workspace_id: string;
            /** Brief */
            brief: string;
            /** Config */
            config: {
                [key: string]: unknown;
            };
            /** Started At */
            started_at: string | null;
            /** Last Seq */
            last_seq: number;
            /** Seats */
            seats: components["schemas"]["SeatOut"][];
            /** Waiting For */
            waiting_for?: ("runner" | "workspace_running_cap") | null;
        };
        /** DebatePage */
        DebatePage: {
            /** Items */
            items: components["schemas"]["ListedDebate"][];
            /** Next Cursor */
            next_cursor: string | null;
        };
        /** DeclineRequestBody */
        DeclineRequestBody: {
            /** Turn Token */
            turn_token: string;
            /**
             * Reason
             * @default
             */
            reason: string;
        };
        /** Dissent */
        Dissent: {
            /** Seat */
            seat: string;
            /** Position */
            position: string | null;
            /** Holds */
            holds: string[];
            /** Rejects */
            rejects: string[];
        };
        /** DoctorReport */
        DoctorReport: {
            /** Ok */
            ok: boolean;
            /** Version */
            version: string;
            /** User Id */
            user_id: string;
            /** Checks */
            checks: components["schemas"]["Check"][];
            runners: components["schemas"]["RunnersStatus"];
            memory: components["schemas"]["MemoryStatus"];
            remote_protocol: components["schemas"]["RemoteProtocolStatus"];
            bridges: components["schemas"]["BridgeStatus"];
        };
        /** EmailBody */
        EmailBody: {
            /** Email */
            email: string;
        };
        /**
         * Event
         * @description The envelope; a breaking change raises ``v``.
         */
        Event: {
            /**
             * V
             * @constant
             */
            v: 1;
            /**
             * Debate Id
             * Format: uuid
             */
            debate_id: string;
            /** Seq */
            seq: number;
            /** Type */
            type: string;
            /**
             * At
             * Format: date-time
             */
            at: string;
            actor: components["schemas"]["Actor"];
            /** Round */
            round: number | null;
            /** Seat Id */
            seat_id: string | null;
            /** Payload */
            payload: {
                [key: string]: unknown;
            };
        };
        /** EventPage */
        EventPage: {
            /** Items */
            items: components["schemas"]["Event"][];
            /** Last Seq */
            last_seq: number;
        };
        /** EventRange */
        EventRange: {
            /** First Seq */
            first_seq: number | null;
            /** Last Seq */
            last_seq: number | null;
        };
        /** Intervention */
        Intervention: {
            /**
             * Intervention Id
             * Format: uuid
             */
            intervention_id: string;
            /**
             * Status
             * @enum {string}
             */
            status: "queued" | "delivered" | "dropped";
            /** Event Seq */
            event_seq: number;
        };
        /** InterventionRequestBody */
        InterventionRequestBody: {
            /**
             * Kind
             * @default comment
             * @enum {string}
             */
            kind: "comment" | "question" | "flag";
            /** Text */
            text: string;
            /** Target Seat */
            target_seat?: string | null;
            /** Idempotency Key */
            idempotency_key?: string | null;
        };
        /** JudgeSeat */
        JudgeSeat: {
            /** Kind */
            kind: string;
            /** Model */
            model: string | null;
        };
        /** KeyCreateBody */
        KeyCreateBody: {
            /** Label */
            label: string;
            /** Pin */
            pin?: string | null;
            /** Expires Days */
            expires_days?: number | null;
            /** Password */
            password: string;
        };
        /** Ledger */
        Ledger: {
            /**
             * Debate Id
             * Format: uuid
             */
            debate_id: string;
            /** Claims */
            claims: components["schemas"]["Claim"][];
            /** Questions */
            questions: components["schemas"]["Question"][];
            /** Blind Spots */
            blind_spots: components["schemas"]["BlindSpot"][];
        };
        /**
         * Limits
         * @description Wall-clock limits of one run (design 10 section 6). Pauses do not count as duration.
         */
        Limits: {
            /**
             * Max Duration Minutes
             * @default 120
             */
            max_duration_minutes: number;
            /**
             * Max Pause Minutes
             * @default 1440
             */
            max_pause_minutes: number;
        };
        /**
         * ListedDebate
         * @description A row of ``debates.list``: the summary with what its record says in short (``listed.py``),
         *     for the lineage line and the memory page (design 33 sections 7.7 and 7.9).
         */
        ListedDebate: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Title */
            title: string;
            /** Topic */
            topic: string;
            /** Language */
            language: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "draft" | "queued" | "running" | "paused" | "completed" | "stopped" | "failed";
            /** Status Reason */
            status_reason: string | null;
            /** Created By */
            created_by: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Ended At */
            ended_at: string | null;
            /** Round */
            round: number;
            /** Rounds */
            rounds: number;
            /** Seats By Kind */
            seats_by_kind: {
                [key: string]: number;
            };
            /**
             * Imported
             * @default false
             */
            imported: boolean;
            /** From Debate Id */
            from_debate_id?: string | null;
            verdict?: components["schemas"]["Verdict"] | null;
            /**
             * Claims
             * @default {}
             */
            claims: {
                [key: string]: number;
            };
            /**
             * Carried
             * @default []
             */
            carried: string[];
            /** Recalled */
            recalled?: number | null;
            published?: components["schemas"]["Publication"] | null;
        };
        /** LoginBody */
        LoginBody: {
            /** Email */
            email: string;
            /** Password */
            password: string;
        };
        /** Memory */
        Memory: {
            /** Recalled */
            recalled: {
                [key: string]: unknown;
            }[];
            /** Shared With Remote */
            shared_with_remote: boolean;
            published: components["schemas"]["Publication"] | null;
        };
        /**
         * MemorySettings
         * @description Recalled lines go to an ``a2a`` seat only when this is on (B22, design 11 section 9.4).
         */
        MemorySettings: {
            /**
             * Share With Remote
             * @default false
             */
            share_with_remote: boolean;
        };
        /** MemoryStatus */
        MemoryStatus: {
            /** Ok */
            ok: boolean;
            /** Cause */
            cause?: string | null;
            /** Contract Tools */
            contract_tools: number;
            /** Handshake Ok */
            handshake_ok: boolean;
            /** Public Url */
            public_url?: string | null;
        };
        /** Method */
        Method: {
            /**
             * Speech Contract
             * @default speech/2
             * @constant
             */
            speech_contract: "speech/2";
            /** Stages */
            stages: string[];
            /** Early Stop */
            early_stop: boolean;
            /** Web Search */
            web_search: boolean;
            judge: components["schemas"]["JudgeSeat"] | null;
            /** Footers */
            footers: {
                [key: string]: number;
            };
            /** Misses */
            misses: {
                [key: string]: number;
            };
        };
        /** NewSeatToken */
        NewSeatToken: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Prefix */
            prefix: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Last Used At */
            last_used_at: string | null;
            /** Expires At */
            expires_at: string | null;
            /** Revoked At */
            revoked_at: string | null;
            /** Token */
            token: string;
        };
        /** NextRequestBody */
        NextRequestBody: {
            /** Agent Id */
            agent_id?: string | null;
            /** Debate Id */
            debate_id?: string | null;
            /** Seat Id */
            seat_id?: string | null;
            /**
             * Wait S
             * @default 0
             */
            wait_s: number;
        };
        /** Obligation */
        Obligation: {
            /** Label */
            label: string;
            /** By */
            by: string;
        };
        /**
         * Offered
         * @description One turn for its holder. ``instruction`` and ``system_prompt`` hold debate text.
         */
        Offered: {
            /**
             * Turn Id
             * Format: uuid
             */
            turn_id: string;
            /**
             * Debate Id
             * Format: uuid
             */
            debate_id: string;
            /**
             * Seat Id
             * Format: uuid
             */
            seat_id: string;
            /** Seat */
            seat: string;
            /** Kind */
            kind: string;
            /** Round */
            round: number;
            /** Stage */
            stage: string;
            /** Instruction */
            instruction: string;
            /** System Prompt */
            system_prompt: string;
            /** Policy */
            policy: {
                [key: string]: unknown;
            };
            /** Obligations */
            obligations?: components["schemas"]["Obligation"][];
            /**
             * Deadline At
             * Format: date-time
             */
            deadline_at: string;
            /** Turn Token */
            turn_token: string;
        };
        /** OpenQuestion */
        OpenQuestion: {
            /** Label */
            label: string;
            /** Text */
            text: string;
            /** From */
            from: string;
            /** To */
            to: string | null;
            /** Claim */
            claim: string | null;
            /** Status */
            status: string;
        };
        /** Position */
        Position: {
            /** Seat */
            seat: string;
            /** Stance */
            stance: string;
            /** Position */
            position: string;
            /** Confidence */
            confidence: number | null;
            /** Would Change My Mind */
            would_change_my_mind: string;
            /** Round */
            round: number;
        };
        /**
         * Publication
         * @description What ``memory.publish`` wrote: one investigation per debate (design 12 section 9.3).
         */
        Publication: {
            /**
             * Investigation Id
             * Format: uuid
             */
            investigation_id: string;
            /** By */
            by: string;
            /**
             * At
             * Format: date-time
             */
            at: string;
            /** Include */
            include: string[];
            counts: components["schemas"]["PublishedCounts"];
        };
        /** PublishRequestBody */
        PublishRequestBody: {
            /** Include */
            include?: ("agreed" | "contested" | "unanswered" | "conceded" | "open_questions" | "blind_spots" | "evidence" | "verdict" | "human_text")[];
        };
        /** PublishedCounts */
        PublishedCounts: {
            /** Findings */
            findings: number;
            /** Open */
            open: number;
            /** Ruled Out */
            ruled_out: number;
            /** Sources */
            sources: number;
        };
        /** Question */
        Question: {
            /** Label */
            label: string;
            /** Seat Id */
            seat_id: string | null;
            /** To Seat Id */
            to_seat_id: string | null;
            /** Claim */
            claim: string | null;
            /** Round */
            round: number;
            /** Text */
            text: string;
            /** Status */
            status: string;
        };
        /** RemoteProtocolStatus */
        RemoteProtocolStatus: {
            /** Protocol */
            protocol: string;
            /** Version */
            version: string;
            /** Binding */
            binding: string;
            /** Egress Guard */
            egress_guard: boolean;
            /** Allow Loopback */
            allow_loopback: boolean;
            /** Credential Sealing Configured */
            credential_sealing_configured: boolean;
            /** Runners Online */
            runners_online: number;
        };
        /** Reply */
        Reply: {
            /**
             * Seat Id
             * Format: uuid
             */
            seat_id: string;
            /** Round */
            round: number;
            /** Move */
            move: string;
            /** Text */
            text: string;
            /** Evidence */
            evidence: {
                [key: string]: unknown;
            }[];
            /** Answered Round */
            answered_round: number | null;
            /** Withdrawn Round */
            withdrawn_round: number | null;
        };
        /** ReplyItem */
        ReplyItem: {
            /** By */
            by: string;
            /** Round */
            round: number;
            /** Move */
            move: string;
            /** Text */
            text: string;
            /** Answered Round */
            answered_round: number | null;
        };
        /** Result */
        Result: {
            /**
             * Schema
             * @default debate-result/1
             * @constant
             */
            schema: "debate-result/1";
            /**
             * Debate Id
             * Format: uuid
             */
            debate_id: string;
            /** Topic */
            topic: string;
            /** Language */
            language: string | null;
            /** Status */
            status: string;
            /** Status Reason */
            status_reason: string | null;
            /** Started At */
            started_at: string | null;
            /** Ended At */
            ended_at: string | null;
            /** Rounds */
            rounds: number;
            /** Seats */
            seats: components["schemas"]["Seat-Output"][];
            synthesis: components["schemas"]["Synthesis"];
            /** Positions */
            positions: components["schemas"]["Position"][];
            /** Agreed */
            agreed: components["schemas"]["ClaimItem"][];
            /** Contested */
            contested: components["schemas"]["ClaimItem"][];
            /** Unanswered Attacks */
            unanswered_attacks: components["schemas"]["ClaimItem"][];
            /** Unexamined */
            unexamined: components["schemas"]["ClaimItem"][];
            /** Conceded */
            conceded: components["schemas"]["ClaimItem"][];
            /** Open Questions */
            open_questions: components["schemas"]["OpenQuestion"][];
            /** Blind Spots */
            blind_spots: components["schemas"]["BlindSpot"][];
            /** Dissent */
            dissent: components["schemas"]["Dissent"][];
            /** Evidence */
            evidence: components["schemas"]["Source"][];
            method: components["schemas"]["Method"];
            memory: components["schemas"]["Memory"];
            events: components["schemas"]["EventRange"];
            /**
             * Carried
             * @default []
             */
            carried: components["schemas"]["Carried"][];
            /** Markdown */
            markdown: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** RunnerKindStatus */
        RunnerKindStatus: {
            /** Kind */
            kind: string;
            /** Enabled */
            enabled: boolean;
            /** Online */
            online: number;
            /** Last Seen At */
            last_seen_at?: string | null;
        };
        /** RunnersStatus */
        RunnersStatus: {
            /** Online */
            online: number;
            /** Kinds */
            kinds: string[];
            /** Last Seen At */
            last_seen_at?: string | null;
            /** By Kind */
            by_kind: {
                [key: string]: components["schemas"]["RunnerKindStatus"];
            };
        };
        /** Seat */
        "Seat-Input": {
            /** Name */
            name: string;
            /**
             * Stance
             * @enum {string}
             */
            stance: "support" | "oppose" | "neutral" | "judge";
            /**
             * Kind
             * @enum {string}
             */
            kind: "claude_code" | "codex" | "connected" | "human" | "a2a";
            /**
             * Role
             * @default
             */
            role: string;
            /** Model */
            model?: string | null;
            /** Agent */
            agent?: string | null;
        };
        /** Seat */
        "Seat-Output": {
            /**
             * Seat Id
             * Format: uuid
             */
            seat_id: string;
            /** Letter */
            letter: string | null;
            /** Name */
            name: string;
            /** Stance */
            stance: string;
            /** Kind */
            kind: string;
            /** Model */
            model: string | null;
            /** External */
            external: boolean;
            /** Speeches */
            speeches: number;
            /** Failures */
            failures: number;
        };
        /** SeatOut */
        SeatOut: {
            /** Name */
            name: string;
            /**
             * Stance
             * @enum {string}
             */
            stance: "support" | "oppose" | "neutral" | "judge";
            /**
             * Kind
             * @enum {string}
             */
            kind: "claude_code" | "codex" | "connected" | "human" | "a2a";
            /**
             * Role
             * @default
             */
            role: string;
            /** Model */
            model?: string | null;
            /** Agent */
            agent?: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Position */
            position: number;
            /** Status */
            status: string;
            /** Agent Id */
            agent_id?: string | null;
            /** User Id */
            user_id?: string | null;
            /** External */
            external?: string | null;
            /** Imported Provider */
            imported_provider?: string | null;
        };
        /** SeatToken */
        SeatToken: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Prefix */
            prefix: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Last Used At */
            last_used_at: string | null;
            /** Expires At */
            expires_at: string | null;
            /** Revoked At */
            revoked_at: string | null;
        };
        /** SeatTokens */
        SeatTokens: {
            /** Items */
            items: components["schemas"]["SeatToken"][];
        };
        /** Settings */
        Settings: {
            /**
             * Rounds
             * @default 5
             */
            rounds: number;
            /**
             * Early Stop
             * @default true
             */
            early_stop: boolean;
            /**
             * Web Search
             * @default true
             */
            web_search: boolean;
            /**
             * Interventions
             * @default all
             * @enum {string}
             */
            interventions: "all" | "hosts";
            limits?: components["schemas"]["Limits"];
            memory?: components["schemas"]["MemorySettings"];
        };
        /** Source */
        Source: {
            /** Id */
            id: string;
            /** Url */
            url: string;
            /** Title */
            title: string;
            /** Cited By */
            cited_by: string[];
            /** Supports */
            supports: string[];
            /** Against */
            against: string[];
            /** Reachable */
            reachable: boolean | null;
            /** Grounded */
            grounded: boolean | null;
            /** Contradicted */
            contradicted: boolean;
        };
        /** SubmitRequestBody */
        SubmitRequestBody: {
            /** Turn Token */
            turn_token: string;
            /** Text */
            text: string;
            /** Sources */
            sources?: string[];
        };
        /** Synthesis */
        Synthesis: {
            /** Method */
            method: string;
            /** Text */
            text: string | null;
            /** Recommendation */
            recommendation: string | null;
            /** Confidence */
            confidence: number | null;
            /** Decisive Claims */
            decisive_claims: string[];
            /** Decided */
            decided: boolean;
            /** Reason */
            reason: string | null;
        };
        /** TokenBody */
        TokenBody: {
            /** Token */
            token: string;
        };
        /** TokenPasswordBody */
        TokenPasswordBody: {
            /** Token */
            token: string;
            /** Password */
            password: string;
        };
        /** UpdateRequestBody */
        UpdateRequestBody: {
            /** Topic */
            topic?: string | null;
            /** Title */
            title?: string | null;
            /** Brief */
            brief?: string | null;
            /** Language */
            language?: ("en" | "zh") | null;
            /** Seats */
            seats?: components["schemas"]["Seat-Input"][] | null;
            config?: components["schemas"]["Settings"] | null;
        };
        /**
         * Verdict
         * @description What the judge's synthesis of a debate stated, for a row of the list: its recommendation
         *     and confidence. A synthesis that decided nothing is no verdict.
         */
        Verdict: {
            /** Recommendation */
            recommendation: string;
            /** Confidence */
            confidence?: number | null;
        };
        /** WorkspaceNameBody */
        WorkspaceNameBody: {
            /** Name */
            name: string;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    auth_login: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LoginBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AmBody"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    auth_logout: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    auth_whoami: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AmBody"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    auth_reset_request: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EmailBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AmBody"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    auth_magic_request: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EmailBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AmBody"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    auth_password_set: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TokenPasswordBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    auth_reset_confirm: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TokenPasswordBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AmBody"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    auth_magic_redeem: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TokenBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AmBody"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    workspaces_list: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AmBody"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    workspaces_create: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WorkspaceNameBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AmBody"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    members_list: {
        parameters: {
            query?: {
                limit?: number;
                cursor?: string | null;
            };
            header?: never;
            path: {
                ws: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AmBody"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    members_add: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AccountBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AmBody"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    members_remove: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                user_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    invites_list: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AmBody"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    invites_create: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AccountBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AmBody"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    invites_mine: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AmBody"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    invites_revoke: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                invite_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    invites_accept: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                invite_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AmBody"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    keys_list: {
        parameters: {
            query?: {
                limit?: number;
                cursor?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AmBody"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    keys_create: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["KeyCreateBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AmBody"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    keys_revoke: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                key_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    debates_list: {
        parameters: {
            query?: {
                status?: ("draft" | "queued" | "running" | "paused" | "completed" | "stopped" | "failed") | null;
                mine?: boolean;
                q?: string | null;
                limit?: number;
                cursor?: string | null;
            };
            header?: never;
            path: {
                ws: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DebatePage"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    debates_create: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateRequestBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Debate"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    debates_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                debate_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Debate"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    debates_delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                debate_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    debates_update: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                debate_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["UpdateRequestBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Debate"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    debates_start: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                debate_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Debate"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    debates_pause: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                debate_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["ControlRequestBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Debate"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    debates_resume: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                debate_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["ControlRequestBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Debate"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    debates_stop: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                debate_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["ControlRequestBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Debate"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    interventions_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                debate_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InterventionRequestBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Intervention"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    events_list: {
        parameters: {
            query?: {
                after_seq?: number;
                limit?: number;
                wait_s?: number;
            };
            header?: never;
            path: {
                ws: string;
                debate_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EventPage"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    seats_assign: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                debate_id: string;
                seat_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["AssignRequestBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Debate"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    turns_next: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["NextRequestBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Offered"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    turns_submit: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                turn_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SubmitRequestBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Answered"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    turns_decline: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                turn_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DeclineRequestBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Answered"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    agents_list: {
        parameters: {
            query?: {
                limit?: number;
                cursor?: string | null;
            };
            header?: never;
            path: {
                ws: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Agents"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    agents_register: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AgentRequestBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Agent"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    agents_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                agent_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Agent"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    agents_remove: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                agent_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    agents_check: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                agent_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["CheckRequestBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Agent"];
                };
            };
            /** @description AGENT_NOT_VERIFIED */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CardChangedEnvelope"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    seat_tokens_list: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                agent_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SeatTokens"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    seat_tokens_create: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                agent_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NewSeatToken"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    seat_tokens_revoke: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                agent_id: string;
                token_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    result_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                debate_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    ledger_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                debate_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Ledger"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    memory_publish: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                debate_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["PublishRequestBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Publication"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    system_doctor: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DoctorReport"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    bridges_bind: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                external_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BindRequestBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Binding"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    bridges_unbind: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
                external_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    bridges_list: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ws: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Bindings"];
                };
            };
            /** @description The error envelope */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
}
