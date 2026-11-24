"""RND-034/AA: isolated experimental authorization/store, never production ExpSM."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import tempfile
from types import MethodType
from uuid import uuid4
import weakref
from scenarios import regulatory_evidence_review as t

SCHEMA='RND034_ISOLATED_REGULATORY_STORE'
VERSION=1
MAX_RECORDS=4
MAX_FILE=1048576
T_PIN='e44a15390cc5042d91922deee478163cb8434c644ef02fc6054c69013f18fb96'
_READBACK=t.RegulatoryEvidenceReviewer.readback

class Invalid(ValueError):pass

def need(value):
    if not value:raise Invalid('REGULATORY_STORE_INVALID')

def raw(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')

def digest(value):return hashlib.sha256(value).hexdigest()

def freeze(value,depth=0,budget=None):
    budget=[0] if budget is None else budget;budget[0]+=1
    need(depth<=24 and budget[0]<=30000)
    if type(value) is list:
        return tuple(freeze(x,depth+1,budget) for x in value)
    need(value is None or type(value) in (str,int,float,bool))
    if type(value) is str:need(len(value)<=1024)
    return value

def pairs(items):
    result={}
    for key,value in items:
        need(key not in result);result[key]=value
    return result

def review_values(values):
    """Historical content validation, not fresh source authority or a permit."""
    need(type(values) is tuple and len(values)==15)
    t.g._scan(values)
    result=t.RegulatoryEvidenceReviewV1(*values)
    need(result.schema=='RND034_REGULATORY_EVIDENCE_REVIEW' and type(result.schema_version) is int and result.schema_version==1)
    need(result.decision=='RETAINABLE_OBSERVATION' and result.evidence_admission=='VALID')
    need(result.authority=='NONE' and result.persisted is False and result.action_utility=='NOT_EVALUATED' and result.terminal is True)
    need(len(result.source)==4 and type(result.identity) is str and bool(result.identity))
    candidate=t.g._validate(result.source[1])
    need(t.policy_kernel(result.source[1])[:3]==(result.decision,result.evidence_admission,result.predicates))
    need(result.context[0]==t.CONFIG and result.context[1]==digest(t.m._raw(t.CONFIG)[0]))
    need(result.context[2]==result.reviewer and len(result.source[2])==10)
    need(result.source[3]==digest(t.m._raw((result.source[0],result.source[1],result.source[2]))[0]))
    return result,candidate

@dataclass(frozen=True,slots=True)
class ExperimentalWriteAuthorization:
    identity:str
    owner:str
    store:str
    destination:str
    review:str
    occurrence:tuple
    policy:tuple
    evidence_digest:str
    writes:int=1

@dataclass(frozen=True,slots=True)
class PersistenceResult:
    status:str
    record_id:str=''
    reason:str=''
    confirmed:bool=False
    authority:str='EXPERIMENTAL_STORE_ONLY'

def read_store(path):
    """Fresh bounded disk reader. No owner/cache/source object is consulted.

    SHA verifies content consistency; trusted experimental storage is the root.
    This is not a cryptographic certificate of original admission/authorization.
    """
    path=Path(path)
    need(not path.is_symlink() and path.is_file())
    with path.open('rb') as handle:data=handle.read(MAX_FILE+1)
    need(len(data)<=MAX_FILE)
    try:store=json.loads(data,object_pairs_hook=pairs,parse_constant=lambda _:need(False))
    except (ValueError,RecursionError,UnicodeError):raise Invalid('STORE_DECODE_REJECTED') from None
    need(type(store) is dict and set(store)=={'schema','version','store','destination','records'})
    need(store['schema']==SCHEMA and type(store['version']) is int and store['version']==VERSION)
    need(type(store['store']) is str and 0<len(store['store'])<=128 and type(store['destination']) is str and len(store['destination'])<=1024)
    records=store['records'];need(type(records) is list and len(records)<=MAX_RECORDS)
    occurrences=set();ids=set();authorizations=set()
    for record in records:
        need(type(record) is dict and set(record)=={'identity','review','authorization','digest'})
        need(type(record['identity']) is str and record['identity'] not in ids);ids.add(record['identity'])
        values=freeze(record['review']);review,candidate=review_values(values)
        authorization=freeze(record['authorization']);need(len(authorization)==9)
        ident,owner,storeid,destination,reviewid,occurrence,policy,evidence,writes=authorization
        need(type(ident) is str and ident not in authorizations);authorizations.add(ident)
        need(type(owner) is str and bool(owner) and storeid==store['store'] and destination==store['destination'])
        need(reviewid==review.identity and occurrence==candidate['occurrence'] and policy==t.CONFIG and evidence==digest(raw(values)))
        need(type(writes) is int and writes==1)
        occurrence_raw=raw(occurrence);need(occurrence_raw not in occurrences);occurrences.add(occurrence_raw)
        need(record['digest']==digest(raw((record['identity'],values,authorization))))
    return store

class RegulatoryPersistenceOwner:
    """Explicit trusted experiment root enrolls original T owners and a fresh path.

    Only /tmp destinations are writable. This deliberate restriction excludes
    production Memory/weights. Durable experiments may archive the resulting file.
    Private state/code and serialized execution are trusted as in C/M/T.
    """
    def __init__(self,reviewers,destination):
        need(type(reviewers) is tuple and 0<len(reviewers)<=MAX_RECORDS)
        need(type(destination) is str and len(destination)<=1024)
        path=Path(destination);need(path.is_absolute() and path==path.resolve() and path.is_relative_to('/tmp'))
        need(path.parent.is_dir() and not path.exists() and not path.is_symlink())
        need(all(type(r) is t.RegulatoryEvidenceReviewer for r in reviewers))
        need(len({id(r) for r in reviewers})==len(reviewers))
        self.identity='experimental-writer:'+str(uuid4());self.store='regulatory-store:'+str(uuid4())
        self.destination=destination;self._path=path;self._reviewers=tuple((r.identity,weakref.ref(r)) for r in reviewers)
        self._permits=();self._spent=set();self._failure=None;self._active=False;self._calls=0
        self._confirmed_digest=None  # independent bounded RAM witness; never read from store
    def _disk_digest(self):
        # Exact committed bytes, bounded read; no codecs or caller protocols.
        need(not self._path.is_symlink())
        if not self._path.exists():return None
        need(self._path.is_file())
        with self._path.open('rb') as handle:data=handle.read(MAX_FILE+1)
        need(len(data)<=MAX_FILE)
        return digest(data)
    def _continuity(self,expected):
        if self._disk_digest()!=expected:raise Invalid('STORE_CONTINUITY_LOST')
    def _reviewer(self,identity):
        need(type(identity) is str)
        reviewer=next((ref() for name,ref in self._reviewers if name==identity),None)
        need(type(reviewer) is t.RegulatoryEvidenceReviewer)
        need(digest(Path(t.__file__).read_bytes())==T_PIN)
        method=reviewer.readback
        need(type(method) is MethodType and method.__self__ is reviewer and method.__func__ is _READBACK)
        return reviewer
    def _verified(self,reviewer_id,review_id,expected=None):
        need(type(review_id) is str and 0<len(review_id)<=1024)
        reviewer=self._reviewer(reviewer_id);result=reviewer.readback(review_id)
        values=t._immutable_payload(result)
        need(result.decision=='RETAINABLE_OBSERVATION' and result.authority=='NONE' and result.persisted is False)
        if expected is not None:need(values==expected)
        return values
    def _enter(self):
        need(self._failure is None and not self._active and self._calls<12)
        self._active=True;self._calls+=1
    def authorize(self,reviewer_id,review_id):
        """An explicit root decision, separate from T retention assessment."""
        entered=False
        try:
            self._enter();entered=True;need(len(self._permits)<MAX_RECORDS)
            values=self._verified(reviewer_id,review_id);review,candidate=review_values(values)
            permit=ExperimentalWriteAuthorization('write-once:'+str(uuid4()),self.identity,self.store,self.destination,review.identity,candidate['occurrence'],t.CONFIG,digest(raw(values)))
            # Capture content before callback-bearing work; final original T
            # readback must still match it. No serialization follows that check.
            frozen=tuple(getattr(permit,name) for name in permit.__slots__)
            self._verified(reviewer_id,review_id,values)
            need(self._failure is None and self._active)
            self._permits+=((permit,frozen,reviewer_id,values),)
            return permit
        except Exception:
            self._failure=self._failure or 'AUTHORIZATION_REJECTED'
            return PersistenceResult('REJECTED',reason=self._failure)
        finally:
            if entered:self._active=False
    def commit(self,permit,destination):
        entered=False;temporary=None;attempted=False
        try:
            self._enter();entered=True
            entry=next((row for row in self._permits if row[0] is permit),None)
            need(entry is not None and type(permit) is ExperimentalWriteAuthorization)
            frozen,reviewer_id,values=entry[1:]
            actual=tuple(getattr(permit,name) for name in permit.__slots__)
            t.g._scan(actual);t.g._immutable(actual)  # exact bounded builtins before equality
            need(actual==frozen)
            need(type(destination) is str and destination==self.destination and permit.identity not in self._spent)
            self._spent.add(permit.identity)  # consumed even on failed/uncertain I/O
            need(self._path==self._path.resolve() and not self._path.is_symlink())
            before_digest=self._disk_digest()
            if self._confirmed_digest is not None and before_digest!=self._confirmed_digest:
                raise Invalid('STORE_CONTINUITY_LOST')
            if before_digest is not None:
                store=read_store(self._path);need(store['store']==self.store and store['destination']==self.destination)
                # Before the first confirmation only a genuinely empty genesis
                # file is allowed; pre-existing records cannot establish trust.
                need(self._confirmed_digest is not None or not store['records'])
            else:store=dict(schema=SCHEMA,version=VERSION,store=self.store,destination=self.destination,records=[])
            occurrence=permit.occurrence
            duplicate=next((r for r in store['records'] if freeze(r['authorization'])[5]==occurrence),None)
            if duplicate is not None:
                self._verified(reviewer_id,permit.review,values)
                need(self._failure is None)
                self._continuity(before_digest)
                return PersistenceResult('DUPLICATE_OCCURRENCE',duplicate['identity'])
            need(len(store['records'])<MAX_RECORDS)
            record_id='regulatory-evidence:'+str(uuid4())
            record=dict(identity=record_id,review=values,authorization=frozen,digest=digest(raw((record_id,values,frozen))))
            store['records'].append(record);encoded=raw(store);need(len(encoded)<=MAX_FILE)
            next_digest=digest(encoded)
            confirmed=PersistenceResult('PERSISTENCE_CONFIRMED',record_id,confirmed=True)
            # Isolated fresh temp file + fsync + atomic replacement, matching the
            # existing ExpSM transaction's durability pattern without its schema.
            fd,temporary=tempfile.mkstemp(prefix='.regulatory-',dir=self._path.parent)
            with os.fdopen(fd,'wb') as handle:handle.write(encoded);handle.flush();os.fsync(handle.fileno())
            self._verified(reviewer_id,permit.review,values)
            need(self._failure is None and self._active)
            self._continuity(before_digest)  # after all source callbacks, before replacement
            attempted=True;os.replace(temporary,self._path);temporary=None
            directory=os.open(self._path.parent,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(directory)
            finally:os.close(directory)
            actual=read_store(self._path)
            need(raw(actual)==encoded)
            self._continuity(next_digest)
            self._confirmed_digest=next_digest  # advance only after confirmed disk/readback
            return confirmed
        except Exception as exc:
            continuity=(type(exc) is Invalid and len(exc.args)==1
                        and type(exc.args[0]) is str and exc.args[0]=='STORE_CONTINUITY_LOST')
            self._failure=self._failure or ('WRITE_OUTCOME_UNCERTAIN' if attempted else 'STORE_CONTINUITY_LOST' if continuity else 'WRITE_REJECTED_OR_FAILED')
            return PersistenceResult('UNCERTAIN' if attempted else 'REJECTED',reason=self._failure)
        finally:
            if temporary is not None:
                try:os.unlink(temporary)
                except OSError:pass
            if entered:self._active=False

if __name__=='__main__':
    import sys
    try:
        store=read_store(sys.argv[1]);print(json.dumps(dict(status='RETRIEVED',store=store),ensure_ascii=False))
    except Exception:
        print(json.dumps(dict(status='REJECTED')));sys.exit(1)
