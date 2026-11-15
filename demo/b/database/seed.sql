-- FICTIONAL brfn-demo-v1 historical catalog only. No messages are sent.
-- Apply once after schema.sql. The db:init command adds ONE selected profile.
INSERT INTO demo_metadata VALUES ('datasetVersion', 'brfn-demo-v1');
INSERT INTO producers VALUES ('SUP-01', 'Fictional Demo Producer');
INSERT INTO products VALUES
    ('PROD-01', 'SUP-01', 'Fictional Affected Product', 'available'),
    ('PROD-OTHER', 'SUP-01', 'Fictional Unrelated Product', 'available');
INSERT INTO customers VALUES
    ('CUS-01', 'Fictional Customer One', 'customer01@brfn.example'),
    ('CUS-02', 'Fictional Customer Two', 'customer02@brfn.example'),
    ('CUS-03', 'Fictional Customer Three', 'customer03@brfn.example');
INSERT INTO orders VALUES
    ('ORD-01', 'CUS-01', 'fulfilled'), ('ORD-02', 'CUS-01', 'fulfilled'),
    ('ORD-03', 'CUS-02', 'fulfilled'), ('ORD-04', 'CUS-03', 'fulfilled');
INSERT INTO order_items VALUES
    ('ORD-01', 'PROD-01'), ('ORD-02', 'PROD-01'),
    ('ORD-03', 'PROD-01'), ('ORD-04', 'PROD-OTHER');
