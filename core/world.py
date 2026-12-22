# Auto-generated world export

LOCALITIES = [
    {
        'description': 'Vilazinha mineradora',
        'id': 1,
        'name': 'Cron',
    },
    {
        'description': 'Capital Palenque, sede da União',
        'id': 2,
        'name': 'Petra',
    },
    {
        'description': 'Cooperativa dos cultivadores',
        'id': 3,
        'name': 'Polo Agrícola de Petra',
    },
    {
        'description': 'Elas cantam à noite',
        'id': 4,
        'name': 'Bosque dos Pererecas',
    },
]

SITES = [
    {
        'description': 'Pequena mas arrumada',
        'id': 1,
        'insulation': True,
        'locality_id': 1,
        'name': 'Casa da Cientista',
        'path_id': None,
        'position_along_path': None,
        'shelter': True,
        'ventilated': False,
    },
    {
        'description': None,
        'id': 2,
        'insulation': False,
        'locality_id': 2,
        'name': 'Portão de entrada',
        'path_id': None,
        'position_along_path': None,
        'shelter': True,
        'ventilated': True,
    },
    {
        'description': 'Unidade de recebimento e beneficiamento',
        'id': 3,
        'insulation': True,
        'locality_id': 3,
        'name': 'Entreposto',
        'path_id': None,
        'position_along_path': None,
        'shelter': True,
        'ventilated': False,
    },
    {
        'description': 'qual rio hein hmmmm',
        'id': 4,
        'insulation': False,
        'locality_id': 4,
        'name': 'Descida pro Rio',
        'path_id': None,
        'position_along_path': None,
        'shelter': False,
        'ventilated': False,
    },
]

PATHS = [
    {
        'description': None,
        'destination_site_id': 2,
        'id': 1,
        'length_m': 11131,
        'origin_site_id': 1,
        'point_conditions': [],
        'segment_conditions': [],
    },
    {
        'description': None,
        'destination_site_id': 3,
        'id': 2,
        'length_m': 2102,
        'origin_site_id': None,
        'point_conditions': [],
        'segment_conditions': [],
    },
    {
        'description': None,
        'destination_site_id': 4,
        'id': 3,
        'length_m': 2102,
        'origin_site_id': None,
        'point_conditions': [],
        'segment_conditions': [],
    },
]

FORKS = [
    {
        'child_path_id': 2,
        'description': None,
        'id': 1,
        'parent_path_id': 1,
        'position_m': 8501,
    },
    {
        'child_path_id': 3,
        'description': None,
        'id': 2,
        'parent_path_id': 2,
        'position_m': 582,
    },
]
