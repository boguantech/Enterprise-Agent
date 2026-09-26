from models import Base, User


def test_dam_identity_is_a_capability_projection_without_password_column():
    assert "hashed_password" not in User.__table__.columns
    assert {column.name for column in User.__table__.columns} >= {
        "id",
        "email",
        "display_name",
        "is_super_admin",
        "status",
    }


def test_dam_foreign_keys_never_cross_the_dam_schema():
    for table in Base.metadata.tables.values():
        if table.schema != "dam":
            continue
        for foreign_key in table.foreign_keys:
            assert foreign_key.target_fullname.startswith("dam.")
