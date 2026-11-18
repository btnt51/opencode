"""Static draft schema fold over captured text; never executes SQL/TypeScript.
The lexer retains exact literals and the grammar folds table/index operations.
Explicit branch selection below is part of the model and needs independent review.
"""
from pathlib import Path
import copy
import hashlib
import json
import re
ROOT = Path('specs/evidence/rust-m0r1-source-schema-fixtures/phase-a')
index = json.loads((ROOT/'state-index.json').read_text())
sources = json.loads((ROOT/'source-index.json').read_text())['sources']

def output(name, obj):
    (ROOT/name).write_text(json.dumps(obj, indent=2, ensure_ascii=False)+'\n')

def source(lineage, path):
    return next(s for s in sources if s['lineage']==lineage and s['path']==path)

def text(lineage, path):
    return (ROOT/source(lineage,path)['capture']).read_text()

def templates(code):
    # Only templates starting a SQL statement are candidates; escaped backticks
    # remain inside their template. Interpolations are retained, not evaluated.
    found=[]
    i=0
    while i<len(code):
        if code[i]!='`':
            i+=1
            continue
        start=i
        i+=1
        content=''
        while i<len(code):
            if code[i]=='\\' and i+1<len(code):
                content+=code[i+1] if code[i+1]=='`' else code[i:i+2]
                i+=2
                continue
            if code[i]=='`':
                i+=1
                break
            content+=code[i]
            i+=1
        if re.match(r'\s*(CREATE|ALTER|DROP|UPDATE|INSERT|DELETE|PRAGMA|SELECT)\b',content,re.I):
            found.append({'line':code.count('\n',0,start)+1,'sql':content.strip()})
    return found

def tokens(sql):
    out=[]
    i=0
    while i<len(sql):
        if sql[i].isspace():
            i+=1
            continue
        if sql.startswith('--',i):
            end=sql.find('\n',i)
            i=len(sql) if end<0 else end+1
            continue
        if sql.startswith('/*',i):
            end=sql.find('*/',i+2)
            i=len(sql) if end<0 else end+2
            continue
        if sql[i] in "`'\"":
            quote=sql[i]
            j=i+1
            while j<len(sql):
                if sql[j]==quote:
                    if j+1<len(sql) and sql[j+1]==quote:
                        j+=2
                        continue
                    j+=1
                    break
                j+=1
            out.append(sql[i:j]);i=j;continue
        if sql[i]=='[':
            j=sql.find(']',i+1)
            j=len(sql) if j<0 else j+1
            out.append(sql[i:j]);i=j;continue
        if sql[i].isalnum() or sql[i]=='_':
            j=i+1
            while j<len(sql) and (sql[j].isalnum() or sql[j]=='_'):
                j+=1
            out.append(sql[i:j]);i=j;continue
        out.append(sql[i]);i+=1
    return out

def unquote(value):
    if value[:1] in ['`','"'] and len(value)>1:return value[1:-1]
    if value[:1]=='[' and len(value)>1:return value[1:-1]
    return value

def groups(items):
    result=[];current=[];depth=0
    for token in items:
        if token==',' and depth==0:
            result.append(current);current=[];continue
        if token=='(':depth+=1
        if token==')':depth-=1
        current.append(token)
    if current:result.append(current)
    return result

def names(items):
    return [unquote(t) for t in items if t not in ['(',')',',']]

def statements(sql, base_line):
    result=[];start=0;i=0;line=base_line;start_line=base_line;quote=None;line_comment=False;block_comment=False
    while i<len(sql):
        char=sql[i]
        if char=='\n':line+=1
        if line_comment:
            if char=='\n':line_comment=False
            i+=1;continue
        if block_comment:
            if sql.startswith('*/',i):block_comment=False;i+=2;continue
            i+=1;continue
        if quote:
            if char==quote:
                if i+1<len(sql) and sql[i+1]==quote:i+=2;continue
                quote=None
            elif char=='\\' and quote in ['"',"'"] and i+1<len(sql):i+=2;continue
            i+=1;continue
        if sql.startswith('--',i):line_comment=True;i+=2;continue
        if sql.startswith('/*',i):block_comment=True;i+=2;continue
        if char in ['"',"'",'`']:quote=char;i+=1;continue
        if char=='[':quote=']';i+=1;continue
        if char==';':
            body=sql[start:i+1]
            if body.strip():result.append({'line':start_line,'sql':body.strip()})
            start=i+1;start_line=base_line+sql.count('\n',0,start)
        i+=1
    body=sql[start:]
    if body.strip():result.append({'line':start_line,'sql':body.strip()})
    return result

def replace_identifier(sql, old, new):
    return ' '.join(('`'+new.replace('`','``')+'`') if token[:1] in ['`','"','['] and unquote(token)==old else new if token==old else token for token in tokens(sql))

def replace_referenced_column(sql, old, new):
    ts=tokens(sql)
    ref=next((i for i,value in enumerate(ts) if value.upper()=='REFERENCES'),None)
    if ref is None:return sql
    opening=next((i for i in range(ref+1,len(ts)) if ts[i]=='('),None)
    if opening is None:return sql
    closing=next((i for i in range(opening+1,len(ts)) if ts[i]==')'),None)
    if closing is None:return sql
    for i in range(opening+1,closing):
        if unquote(ts[i])==old and ts[i][:1] not in ["'"]:
            ts[i]='`'+new.replace('`','``')+'`'
    return ' '.join(ts)

def replace_referenced_table(sql, old, new):
    ts=tokens(sql)
    ref=next((i for i,value in enumerate(ts) if value.upper()=='REFERENCES'),None)
    if ref is None or ref+1>=len(ts) or unquote(ts[ref+1])!=old:return sql
    ts[ref+1]='`'+new.replace('`','``')+'`'
    return ' '.join(ts)

def replace_qualifier(sql, old, new):
    ts=tokens(sql)
    for i in range(len(ts)-2):
        if unquote(ts[i])==old and ts[i][:1] not in ["'"] and ts[i+1]=='.':
            ts[i]='`'+new.replace('`','``')+'`'
    return ' '.join(ts)

def contains_identifier(sql, name):
    return any(token[:1] not in ["'"] and unquote(token)==name for token in tokens(sql))

def index_terms(items):
    groups_out=[]
    for term in groups(items):
        sql=' '.join(term)
        ident=r'(?:`(?:``|[^`])+`|"(?:""|[^"])+"|[A-Za-z_][A-Za-z0-9_]*)'
        match=re.fullmatch(r'('+ident+r'\.)?('+ident+r')(?:\s+COLLATE\s+'+ident+r')?(?:\s+(?:ASC|DESC))?',sql,re.I)
        groups_out.append({'sql':sql,'column':unquote(match.group(2)) if match else None})
    return groups_out

def column(items):
    upper=[t.upper() for t in items]
    default=None
    if 'DEFAULT' in upper:
        n=upper.index('DEFAULT')+1
        ending=next((i for i in range(n,len(items)) if upper[i] in ['NOT','PRIMARY','REFERENCES','UNIQUE','CHECK','CONSTRAINT']),len(items))
        default=' '.join(items[n:ending])
    return {'name':unquote(items[0]), 'type':items[1], 'not_null':'NOT' in upper and 'NULL' in upper,
            'primary_key':'PRIMARY' in upper, 'default_sql':default, 'definition_sql':' '.join(items)}

def fold(tables, statement, unresolved):
    parts=statements(statement['sql'],statement.get('line',1))
    if len(parts)>1:
        for part in parts:
            fold(tables,{**statement,**part},unresolved)
        return
    if parts:statement={**statement,**parts[0]}
    ts=tokens(statement['sql'])
    if not ts:return
    us=[t.upper() for t in ts]
    evidence={k:statement[k] for k in ['source','line','revision'] if k in statement}
    if us[:2]==['CREATE','TABLE']:
        n=2
        if_not_exists=us[n:n+3]==['IF','NOT','EXISTS']
        if if_not_exists:n+=3
        name=unquote(ts[n]); n+=1
        if name in tables:
            if if_not_exists:return
            unresolved.append({'issue':'unconditional CREATE TABLE name collision','name':name,'statement':statement});return
        end=len(ts)-1 if ts[-1]==';' else len(ts)
        body=ts[n+1:end-1]
        table={'name':name,'columns':[],'primary_key':[],'foreign_keys':[],'indexes':[], 'constraints':[], 'create_sql':statement['sql'],'evidence':evidence}
        for segment in groups(body):
            su=[t.upper() for t in segment]
            if su[0] in ['CONSTRAINT','PRIMARY','FOREIGN','UNIQUE','CHECK']:
                table['constraints'].append(' '.join(segment))
                if 'FOREIGN' in su:
                    p=su.index('KEY')+1;q=su.index('REFERENCES');o=segment.index('(',q)
                    table['foreign_keys'].append({'columns':names(segment[p:q]),'references_table':unquote(segment[q+1]),
                        'references_columns':names(segment[o:segment.index(')',o)+1]),'definition_sql':' '.join(segment),'inline':False})
                elif 'PRIMARY' in su:
                    table['primary_key']=names(segment[su.index('KEY')+1:])
                continue
            col=column(segment);table['columns'].append(col)
            if col['primary_key']:table['primary_key'].append(col['name'])
            if 'REFERENCES' in su:
                reference=su.index('REFERENCES');opening=segment.index('(',reference)
                table['foreign_keys'].append({'columns':[col['name']],'references_table':unquote(segment[reference+1]),
                    'references_columns':names(segment[opening:segment.index(')',opening)+1]),'definition_sql':' '.join(segment),'inline':True})
        tables[name]=table;return
    if us[0]=='CREATE' and ('INDEX' in us[:3]):
        p=us.index('INDEX')+1
        if_not_exists=us[p:p+3]==['IF','NOT','EXISTS']
        if if_not_exists:p+=3
        name=unquote(ts[p]);q=us.index('ON');table=unquote(ts[q+1])
        owner=next((value['name'] for value in tables.values() for value in value['indexes'] if value['name']==name),None)
        if owner is not None:
            if if_not_exists:return
            unresolved.append({'issue':'unconditional CREATE INDEX name collision','name':name,'existing_table':owner,'new_table':table,'statement':statement});return
        start=q+2
        opening=ts.index('(',start);depth=0;closing=None
        for j in range(opening,len(ts)):
            if ts[j]=='(':depth+=1
            if ts[j]==')':
                depth-=1
                if depth==0:closing=j;break
        if closing is None:
            unresolved.append({'issue':'unclosed CREATE INDEX term list','statement':statement});return
        terms=index_terms(ts[opening+1:closing])
        where=next((j for j in range(closing+1,len(ts)) if ts[j].upper()=='WHERE'),None)
        idx={'name':name,'unique':'UNIQUE' in us[:3],'columns':[term['column'] for term in terms],'terms_sql':[term['sql'] for term in terms],
            'where_sql':' '.join(ts[where+1:]).rstrip(' ;') if where is not None else None,'definition_sql':statement['sql'],'evidence':evidence}
        if table not in tables:unresolved.append({'issue':'index targets absent table','statement':statement});return
        tables[table]['indexes'].append(idx);return
    if us[:2]==['DROP','INDEX']:
        name=unquote(ts[4] if us[2:4]==['IF','EXISTS'] else ts[2])
        for table in tables.values():table['indexes']=[i for i in table['indexes'] if i['name']!=name]
        return
    if us[:2]==['DROP','TABLE']:
        name=unquote(ts[4] if us[2:4]==['IF','EXISTS'] else ts[2])
        if name not in tables and 'IF' not in us:unresolved.append({'issue':'drop targets absent table','statement':statement})
        tables.pop(name,None);return
    if us[:2]==['ALTER','TABLE']:
        name=unquote(ts[2]);op=us[3]
        if name not in tables:unresolved.append({'issue':'alter targets absent table','statement':statement});return
        table=tables[name]
        if op=='ADD':
            n=5 if us[4]=='COLUMN' else 4
            col=column([t for t in ts[n:] if t!=';'])
            if col['name'] in [c['name'] for c in table['columns']]:
                unresolved.append({'issue':'duplicate add (guard requires review)','statement':statement});return
            table['columns'].append(col);return
        if op=='DROP' and us[4]=='COLUMN':
            col=unquote(ts[5])
            if col not in [value['name'] for value in table['columns']]:
                unresolved.append({'issue':'DROP COLUMN targets absent column','table':name,'column':col,'statement':statement});return
            dependent_indexes=[index['name'] for index in table['indexes'] if any(contains_identifier(term,col) for term in index.get('terms_sql',index.get('columns',[]))) or (index.get('where_sql') and contains_identifier(index['where_sql'],col))]
            dependent_constraints=[value for value in table['constraints'] if contains_identifier(value,col)]
            dependent_constraints.extend(value['definition_sql'] for value in table['columns'] if value['name']!=col and contains_identifier(value['definition_sql'],col))
            dependent_constraints.extend(fk['definition_sql'] for fk in table['foreign_keys'] if (col in fk['columns'] and not fk.get('inline')) or (fk['references_table']==name and col in fk['references_columns']))
            dependent_constraints.extend(fk['definition_sql'] for target in tables.values() if target['name']!=name for fk in target['foreign_keys'] if fk['references_table']==name and col in fk['references_columns'])
            if col in table['primary_key']:dependent_constraints.append('PRIMARY KEY '+col)
            if dependent_indexes or dependent_constraints:
                unresolved.append({'issue':'DROP COLUMN has retained index/constraint dependency','column':col,'indexes':dependent_indexes,'constraints':dependent_constraints,'statement':statement})
            table['columns']=[c for c in table['columns'] if c['name']!=col]
            table['foreign_keys']=[fk for fk in table['foreign_keys'] if not (fk.get('inline') and col in fk['columns'])]
            return
        if op=='RENAME' and us[4]=='TO':
            new=unquote(ts[5])
            if new in tables:
                unresolved.append({'issue':'ALTER TABLE RENAME target collision','old_name':name,'new_name':new,'statement':statement});return
            table['name']=new;tables[new]=tables.pop(name)
            for target in tables.values():
                for fk in target['foreign_keys']:
                    if fk['references_table']==name:
                        fk['references_table']=new
                        fk['definition_sql']=replace_referenced_table(fk['definition_sql'],name,new)
                target['constraints']=[replace_referenced_table(value,name,new) for value in target['constraints']]
                for col in target['columns']:
                    if 'REFERENCES' in [token.upper() for token in tokens(col['definition_sql'])]:
                        col['definition_sql']=replace_referenced_table(col['definition_sql'],name,new)
                for index in target['indexes']:
                    index['terms_sql']=[replace_qualifier(term,name,new) for term in index.get('terms_sql',[])]
                    if index.get('where_sql'):index['where_sql']=replace_qualifier(index['where_sql'],name,new)
            return
        if op=='RENAME' and us[4]=='COLUMN':
            old=unquote(ts[5]);new=unquote(ts[7])
            if old not in [col['name'] for col in table['columns']] or new in [col['name'] for col in table['columns']]:
                unresolved.append({'issue':'ALTER TABLE RENAME COLUMN missing/colliding column','table':name,'old_name':old,'new_name':new,'statement':statement});return
            for col in table['columns']:
                if col['name']==old:
                    col['name']=new
                    col['definition_sql']=replace_identifier(col['definition_sql'],old,new)
                    if col['default_sql']:col['default_sql']=replace_identifier(col['default_sql'],old,new)
            table['primary_key']=[new if c==old else c for c in table['primary_key']]
            table['constraints']=[replace_identifier(value,old,new) for value in table['constraints']]
            for fk in table['foreign_keys']:
                fk['columns']=[new if value==old else value for value in fk['columns']]
                fk['references_columns']=[new if value==old else value for value in fk['references_columns']]
                fk['definition_sql']=replace_identifier(fk['definition_sql'],old,new)
            for target in tables.values():
                foreign_constraints=[i for i,value in enumerate(target['constraints']) if 'FOREIGN' in [token.upper() for token in tokens(value)]]
                table_foreign_keys=[fk for fk in target['foreign_keys'] if not fk.get('inline')]
                for fk_index,fk in enumerate(table_foreign_keys):
                    if fk['references_table']==table['name']:
                        fk['references_columns']=[new if value==old else value for value in fk['references_columns']]
                        fk['definition_sql']=replace_referenced_column(fk['definition_sql'],old,new)
                        if fk_index<len(foreign_constraints):
                            constraint_index=foreign_constraints[fk_index]
                            target['constraints'][constraint_index]=replace_referenced_column(target['constraints'][constraint_index],old,new)
            for index in table['indexes']:
                index['terms_sql']=[replace_identifier(term,old,new) for term in index.get('terms_sql',[])]
                index['columns']=[new if value==old else value for value in index['columns']]
                if index.get('where_sql'):index['where_sql']=replace_identifier(index['where_sql'],old,new)
            return
        unresolved.append({'issue':'unhandled ALTER operation','statement':statement});return
    if us[0] in ['CREATE','ALTER','DROP']:unresolved.append({'issue':'unhandled structural SQL','statement':statement})

operations={}
for s in sources:
    if '/database/migration/' not in s['path']:continue
    revision=Path(s['path']).stem
    code=(ROOT/s['capture']).read_text()
    operations[(s['lineage'],revision)]=[{**o,'revision':revision,'source':s['capture']} for o in templates(code)]
ordered_operations=[]
for (lineage,revision),values in operations.items():
    revised=[]
    for operation in values:
        ordered=[]
        for part in statements(operation['sql'],operation['line']):
            first=tokens(part['sql'])[0].upper()
            classification='schema_ddl' if first in ['CREATE','ALTER','DROP'] else 'data_manipulation' if first in ['INSERT','UPDATE','DELETE','REPLACE'] else 'control_or_query'
            ordered.append({**part,'classification':classification,'source':operation['source'],'revision':revision})
        revised.append({**operation,'ordered_statements':ordered})
    ordered_operations.append({'lineage':lineage,'revision':revision,'operations':revised})
output('revision-operations.json', ordered_operations)

# Loose Psylocke's marker branch returns before CREATE kv; delimit by exact
# source line position, not SQL hash equality or an assumed merged endpoint.
def selected(lineage,revision,bridge=False):
    ops=operations[(lineage,revision)]
    if revision=='20260804233008_loose_psylocke':
        boundary=next(o['line'] for o in ops if 'CREATE TABLE IF NOT EXISTS `kv`' in o['sql'])
        return [o for o in ops if (o['line']<boundary if bridge else o['line']>=boundary)]
    return ops

snapshots=[]
for lineage in ['current','historical','bridge']:
    tables={};issues=[]
    relevant=[s for s in index['states'] if s['lineage']==lineage]
    revisions=relevant[-1]['ordered_revision_ids']
    for revision in revisions:
        origin='historical' if lineage=='historical' or (lineage=='bridge' and revision in index['states'][48+56]['ordered_revision_ids']) else 'current'
        for op in selected(origin,revision,lineage=='bridge'):
            fold(tables,op,issues)
        endpoint=next((s for s in relevant if s['revision']==revision),None)
        if endpoint:
            snapshots.append({**endpoint,'tables':copy.deepcopy(list(tables.values())), 'unresolved_structural_facts':copy.deepcopy(issues),
                'structural_model':'static grammar fold; exact source SQL retained; independent review pending',
                'evidence_kind':'K','runtime_established':False})

next_code=text('current','packages/core/test/v1-migration.test.ts')
for profile,label in [('full','imports previous V2 sessions and messages containing apostrophes'),('minimal','imports previous V2 databases missing newer nullable columns')]:
    begin=next_code.index('test("'+label+'"')
    end=next_code.index('source.close()',begin)
    ddl=[o for o in templates(next_code[begin:end]) if o['sql'].startswith('CREATE TABLE')]
    tables={};issues=[]
    # This fixture literal contains several SQL statements. The SQL token lexer
    # protects quoted semicolons; each DDL segment is split with quote awareness.
    for literal in ddl:
        parts=[];start=0;quote=None;i=0;sql=literal['sql']
        while i<len(sql):
            ch=sql[i]
            if quote:
                if ch==quote:
                    if i+1<len(sql) and sql[i+1]==quote:i+=2;continue
                    quote=None
            elif ch in "'\"`":quote=ch
            elif ch==';':parts.append(sql[start:i+1]);start=i+1
            i+=1
        for part in parts:
            if part.strip().startswith('CREATE TABLE'):
                fold(tables,{'sql':part.strip(),'line':next_code.count('\n',0,begin)+literal['line'],'source':source('current','packages/core/test/v1-migration.test.ts')['capture'],'revision':profile},issues)
    endpoint=next(s for s in index['states'] if s['schema_id']=='next:'+profile)
    snapshots.append({**endpoint,'tables':list(tables.values()),'unresolved_structural_facts':issues,'structural_model':'exact pinned test-profile DDL; not executed','evidence_kind':'K','runtime_established':False})

# No coalescing on schema hashes. Representation and journal identities remain
# independent state dimensions even when all DDL operations match.
for s in snapshots:
    s['structure_sha256']=hashlib.sha256(json.dumps(s['tables'],sort_keys=True).encode()).hexdigest()
    s['equivalent_to']=[]
    s['equivalence_proof']='No equivalence asserted; retain distinct lineage, revision, representation, branch and journal identity.'
output('structural-snapshots-draft.json',snapshots)
print(json.dumps({'snapshots':len(snapshots),'structural_questions':sum(len(s['unresolved_structural_facts']) for s in snapshots),'operation_modules':len(operations)}))
