"""CLI: serve, migrate, keys, seed-demo, bench."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from uuid import UUID


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="redline-room")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_serve = sub.add_parser("serve", help="Run Granian ASGI server")
    p_serve.add_argument("--host", default="0.0.0.0")
    p_serve.add_argument("--port", type=int, default=8080)
    p_serve.add_argument("--instance-id", default=None)

    sub.add_parser("migrate", help="alembic upgrade head")

    p_keys = sub.add_parser("keys", help="PASETO key utilities")
    keys_sub = p_keys.add_subparsers(dest="keys_cmd", required=True)
    keys_sub.add_parser("generate", help="Print Ed25519 PASERK pair for .env")

    p_seed = sub.add_parser("seed-demo", help="Seed synthetic demo room")
    p_seed.add_argument("--seed", type=int, default=42)

    p_bench = sub.add_parser("bench", help="Run FR-47 benchmark")
    p_bench.add_argument("--url", default="ws://localhost:8188")
    p_bench.add_argument("--clients", type=int, default=20)
    p_bench.add_argument("--rate", type=float, default=5)
    p_bench.add_argument("--duration", type=int, default=30)

    args = parser.parse_args(argv)

    if args.cmd == "keys" and args.keys_cmd == "generate":
        return cmd_keys_generate()
    if args.cmd == "migrate":
        return cmd_migrate()
    if args.cmd == "serve":
        return cmd_serve(args)
    if args.cmd == "seed-demo":
        return asyncio.run(cmd_seed_demo(args.seed))
    if args.cmd == "bench":
        return cmd_bench(args)
    return 1


def cmd_keys_generate() -> int:
    from redline_room.auth.paseto import generate_keypair

    pub, sec = generate_keypair()
    print(f"PASETO_PUBLIC_KEY={pub}")
    print(f"PASETO_SECRET_KEY={sec}")
    return 0


def cmd_migrate() -> int:
    from alembic import command
    from alembic.config import Config

    cfg = Config("alembic.ini")
    command.upgrade(cfg, "head")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    import os

    if args.instance_id:
        os.environ["INSTANCE_ID"] = args.instance_id
    from granian.constants import Interfaces
    from granian.server import Server

    server = Server(
        "redline_room.app:create_app",
        address=args.host,
        port=args.port,
        interface=Interfaces.ASGI,
        factory=True,
    )
    server.serve()
    return 0


async def cmd_seed_demo(seed: int) -> int:
    from pycrdt import Array, Doc, Map, Text

    from redline_room.auth import paseto
    from redline_room.config import get_settings
    from redline_room.db.engine import create_engine, create_session_factory
    from redline_room.db.models import Party
    from redline_room.db.repositories import members as members_repo
    from redline_room.db.repositories import rooms as rooms_repo
    from redline_room.db.repositories import snapshots as snap_repo
    from redline_room.doc.schema import ensure_empty_doc
    from redline_room.export.docx_import import import_template, load_template_json
    from redline_room.versions import service as ver_svc

    settings = get_settings()
    engine = create_engine(settings.database_url)
    factory = create_session_factory(engine)

    fixture = Path("fixtures/contracts/supply_synthetic.json")
    template = load_template_json(fixture.read_bytes())

    async with factory() as session:
        users = {}
        for email, name in [
            ("alice@example.test", "Alice"),
            ("bob@example.test", "Bob"),
            ("carol@example.test", "Carol"),
        ]:
            u = await members_repo.get_user_by_email(session, email)
            if u is None:
                u = await members_repo.create_user(session, email=email, display_name=name)
            users[email] = u

        room = await rooms_repo.create_room(
            session, title="Договор поставки (синтетический)", created_by=users["alice@example.test"].id
        )
        buyer = Party(room_id=room.id, code="buyer", name='ООО "Альфа-Синтетик"')
        supplier = Party(room_id=room.id, code="supplier", name='АО "Бета-Тест"')
        session.add_all([buyer, supplier])
        await session.flush()

        await members_repo.add_membership(
            session,
            room_id=room.id,
            user_id=users["alice@example.test"].id,
            party_id=buyer.id,
            role="owner",
            can_approve=True,
        )
        await members_repo.add_membership(
            session,
            room_id=room.id,
            user_id=users["bob@example.test"].id,
            party_id=buyer.id,
            role="editor",
            can_approve=True,
        )
        await members_repo.add_membership(
            session,
            room_id=room.id,
            user_id=users["carol@example.test"].id,
            party_id=supplier.id,
            role="suggester",
            can_approve=True,
        )

        doc = Doc()
        import_template(doc, template, room_id=str(room.id))

        # two synthetic suggestions on clause 1 body
        clauses = doc.get("clauses", type=Array)
        if len(clauses) > 0:
            c0 = clauses[0]
            assert isinstance(c0, Map)
            body = c0.get("body")
            assert isinstance(body, Text)
            import json
            from datetime import UTC, datetime

            with doc.transaction():
                payload = json.dumps(
                    {
                        "id": "11111111-1111-4111-8111-111111111111",
                        "author": str(users["carol@example.test"].id),
                        "party": "supplier",
                        "at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                    },
                    separators=(",", ":"),
                )
                body.insert(0, "Synthetic ", attrs={"ins": payload})
                payload2 = json.dumps(
                    {
                        "id": "22222222-2222-4222-8222-222222222222",
                        "author": str(users["carol@example.test"].id),
                        "party": "supplier",
                        "at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                    },
                    separators=(",", ":"),
                )
                # mark a short del range if enough text
                s = str(body)
                if len(s) > 20:
                    body.format(15, 20, {"del": payload2})

        state = doc.get_update()
        await snap_repo.save(session, room_id=room.id, last_seq=0, state=state)
        v = await ver_svc.create_version(
            session,
            room_id=room.id,
            doc=doc,
            label="v1",
            note="seed",
            created_by=users["alice@example.test"].id,
        )
        await session.commit()

        tokens = {}
        for email, u in users.items():
            tokens[email] = paseto.issue_token(
                secret_paserk=settings.paseto_secret_key,
                sub=str(u.id),
                ttl_seconds=settings.rest_token_ttl,
            )

    await engine.dispose()
    print(f"ROOM_ID={room.id}")
    print(f"ALICE_TOKEN={tokens['alice@example.test']}")
    print(f"BOB_TOKEN={tokens['bob@example.test']}")
    print(f"CAROL_TOKEN={tokens['carol@example.test']}")
    print(f"VERSION={v.number}")
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    script = Path(__file__).resolve().parents[2] / "scripts" / "bench_room.py"
    if script.exists():
        import runpy

        sys.argv = [
            str(script),
            "--url",
            args.url,
            "--clients",
            str(args.clients),
            "--rate",
            str(args.rate),
            "--duration",
            str(args.duration),
        ]
        runpy.run_path(str(script), run_name="__main__")
        return 0
    print("bench script missing", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
