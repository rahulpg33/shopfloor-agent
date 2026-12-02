-- Fictional demo data for "Werk Nord". Not real company data.

INSERT INTO machines (id, name, machine_type, line, status, operating_hours, last_maintenance) VALUES
    ('CNC-01', '3-axis milling centre',             'cnc_mill',            'Line 1',    'running',     8420,  '2026-10-02'),
    ('CNC-03', '5-axis milling centre',             'cnc_mill',            'Line 2',    'warning',     11840, '2026-06-14'),
    ('IMM-02', 'Injection moulding machine 250 t',  'injection_moulding',  'Line 1',    'running',     15200, '2026-09-20'),
    ('WLD-01', 'Robotic welding cell',              'robot_welder',        'Line 3',    'down',        6310,  '2026-08-05'),
    ('CNV-04', 'Assembly conveyor',                 'conveyor',            'Line 3',    'running',     20400, '2026-11-03'),
    ('CMP-01', 'Screw air compressor',              'compressor',          'Utilities', 'maintenance', 30150, '2026-11-24');

INSERT INTO tickets (machine_id, title, priority, status, created_by, created_at) VALUES
    ('WLD-01', 'Robot stops with axis 4 servo fault',   'high',   'open',        'operator_anna',    now() - interval '3 hours'),
    ('CNC-03', 'Spindle vibration above warning limit', 'medium', 'in_progress', 'technician_marco', now() - interval '2 days'),
    ('CMP-01', 'Scheduled 30,000 h service',            'low',    'in_progress', 'technician_marco', now() - interval '1 day'),
    ('IMM-02', 'Hydraulic oil leak at clamp unit',      'medium', 'closed',      'operator_lena',    now() - interval '12 days');

INSERT INTO spare_parts (id, name, machine_type, quantity, location) VALUES
    ('P-1042', 'Spindle bearing set',                 'cnc_mill',           2,  'Store A, shelf 3'),
    ('P-1043', 'Spindle drive belt',                  'cnc_mill',           0,  'Store A, shelf 3'),
    ('P-2010', 'Servo motor, axis 4',                 'robot_welder',       1,  'Store B, shelf 1'),
    ('P-2011', 'Welding torch nozzle (pack of 10)',   'robot_welder',       25, 'Store B, shelf 2'),
    ('P-3005', 'Hydraulic seal kit',                  'injection_moulding', 4,  'Store A, shelf 7'),
    ('P-4001', 'Air filter element',                  'compressor',         3,  'Store C, shelf 1'),
    ('P-5002', 'Conveyor belt section, 2 m',          'conveyor',           1,  'Store C, shelf 4');