"""Write the schema files of the persona packets' source types into schemas/, beside the bench's own."""
from taibench import schemas

from . import sources


def write_all():
    sources.register()
    return schemas.write_all()


if __name__ == "__main__":
    for p in write_all():
        print(p.name)
