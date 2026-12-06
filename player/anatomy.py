from core.defs.player import INJURY_TYPES
from db.models.player_body import BodyNode
from db.repository.player import PlayerRepository


class Anatomy:
    def __init__(
        self, player_id, player_repo: PlayerRepository
    ):
        self.player_id = player_id
        self.repo = player_repo
        self.head = self.repo.create_body_tree(
            self.player_id
        )
        self.by_name = {}
        self._index_tree(self.head)

    def _index_tree(self, node: BodyNode):
        self.by_name[node.name] = node
        for child in node.children:
            self._index_tree(child)

    def get_bodynode_by_name(
        self, name: str
    ) -> BodyNode | None:
        return self.by_name[name]

    def set_bodynode_stat(
        self, node_str, stat, val, add=False
    ):
        node = self.get_bodynode_by_name(node_str)
        self.repo.set_node_stat(node, stat, val, add)

    def get_head_health(self):
        raise NotImplementedError()

    def get_injury_data(self, player_id):
        nodes = self.repo.get_complete_body(player_id)
        return {
            node.name: {
                k: v
                for k, v in node.__dict__.items()
                if v and k in INJURY_TYPES
            }
            for node in nodes
        }
