"""Bounded educational syntax diagnostics. Never imports or executes user code."""
import ast
import json

def inspect_source(language,source):
    if language not in {"python","json"} or not isinstance(source,str) or not source.strip() or len(source)>20000:
        raise ValueError("Choose Python or JSON and provide up to 20000 characters")
    findings=[]
    def pairs(items):
        result={}
        for k,v in items:
            if k in result:raise ValueError("Duplicate JSON object key")
            result[k]=v
        return result
    def constant(value):
        raise ValueError("Non-finite JSON constant")
    try:
        if language=="python":
            tree=ast.parse(source,mode="exec")
            nodes=list(ast.walk(tree))
            if len(nodes)>5000:raise ValueError("Source is too complex")
            # Compile the AST for syntax/context validation only; never execute the code object.
            compile(tree,"<static-review>","exec")
        else:
            json.loads(source,object_pairs_hook=pairs,parse_constant=constant)
    except (SyntaxError,json.JSONDecodeError) as exc:
        findings.append({"message":str(exc.msg),"line":exc.lineno,"column":getattr(exc,"offset",None) or getattr(exc,"colno",None)})
    except (ValueError,RecursionError,OverflowError):
        findings.append({"message":"Invalid or overly complex source, duplicate key or non-finite JSON value","line":None,"column":None})
    return {"language":language,"syntax_valid":not findings,"findings":findings,"executed":False,
            "scope":"Parser diagnostics only; runtime behavior, security and correctness are not verified."}
