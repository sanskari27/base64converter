#!/usr/bin/env python3
"""
Script to convert large zip files to base64 (split into chunks) and back.
Useful for uploading large files to git repositories.
"""

import base64
import os
import sys
from pathlib import Path

# Size of each chunk in bytes (50 MB for base64 output to stay within GitHub limits)
CHUNK_SIZE = 20 * 1024 * 1024  # 50 MB


def zip_to_base64_chunks(zip_file_path, output_prefix=None):
    """
    Convert a zip file to base64 and split into multiple files.
    
    Args:
        zip_file_path: Path to the zip file
        output_prefix: Prefix for output files (default: same as input without .zip)
    """
    zip_path = Path(zip_file_path)
    
    if not zip_path.exists():
        print(f"Error: File '{zip_file_path}' not found!")
        return False
    
    if output_prefix is None:
        output_prefix = str(zip_path.with_suffix(''))
    
    print(f"Reading file: {zip_file_path}")
    file_size = zip_path.stat().st_size
    print(f"File size: {file_size:,} bytes ({file_size / (1024*1024):.2f} MB)")
    
    # Read and encode the entire file
    print("Encoding to base64...")
    with open(zip_path, 'rb') as f:
        file_data = f.read()
        base64_data = base64.b64encode(file_data)
    
    print(f"Base64 size: {len(base64_data):,} bytes ({len(base64_data) / (1024*1024):.2f} MB)")
    
    # Split into chunks
    total_chunks = (len(base64_data) + CHUNK_SIZE - 1) // CHUNK_SIZE
    print(f"Splitting into {total_chunks} chunk(s) of max {CHUNK_SIZE / (1024*1024):.0f} MB each...")
    
    for i in range(total_chunks):
        start = i * CHUNK_SIZE
        end = min((i + 1) * CHUNK_SIZE, len(base64_data))
        chunk = base64_data[start:end]
        
        chunk_filename = f"{output_prefix}.b64.{i+1:03d}"
        with open(chunk_filename, 'wb') as f:
            f.write(chunk)
        
        chunk_size_mb = len(chunk) / (1024*1024)
        print(f"  Created: {chunk_filename} ({chunk_size_mb:.2f} MB)")
    
    # Create a manifest file
    manifest_filename = f"{output_prefix}.b64.manifest"
    with open(manifest_filename, 'w') as f:
        f.write(f"original_file={zip_path.name}\n")
        f.write(f"original_size={file_size}\n")
        f.write(f"base64_size={len(base64_data)}\n")
        f.write(f"chunk_count={total_chunks}\n")
        f.write(f"chunk_size={CHUNK_SIZE}\n")
    
    print(f"\nCreated manifest: {manifest_filename}")
    print(f"\n✓ Successfully converted {zip_path.name} to {total_chunks} base64 chunk(s)")
    return True


def base64_chunks_to_zip(manifest_or_prefix, output_file=None):
    """
    Reconstruct a zip file from base64 chunks.
    
    Args:
        manifest_or_prefix: Path to manifest file or prefix of base64 chunks
        output_file: Output zip file path (default: read from manifest or infer)
    """
    # Determine if input is manifest or prefix
    manifest_path = Path(manifest_or_prefix)
    
    if manifest_path.suffix == '.manifest':
        prefix = str(manifest_path).replace('.b64.manifest', '')
    else:
        prefix = manifest_or_prefix
        manifest_path = Path(f"{prefix}.b64.manifest")
    
    # Read manifest if it exists
    original_filename = None
    chunk_count = None
    
    if manifest_path.exists():
        print(f"Reading manifest: {manifest_path}")
        with open(manifest_path, 'r') as f:
            for line in f:
                key, value = line.strip().split('=', 1)
                if key == 'original_file':
                    original_filename = value
                elif key == 'chunk_count':
                    chunk_count = int(value)
    
    # Find all chunk files
    chunk_files = sorted(Path('.').glob(f"{Path(prefix).name}.b64.[0-9][0-9][0-9]"))
    
    if not chunk_files:
        print(f"Error: No chunk files found matching pattern '{Path(prefix).name}.b64.XXX'")
        return False
    
    if chunk_count and len(chunk_files) != chunk_count:
        print(f"Warning: Manifest says {chunk_count} chunks, but found {len(chunk_files)} files")
    
    print(f"Found {len(chunk_files)} chunk file(s)")
    
    # Determine output filename
    if output_file is None:
        if original_filename:
            output_file = original_filename
        else:
            output_file = f"{Path(prefix).name}.zip"
    
    # Combine all chunks
    print("Combining chunks...")
    base64_data = b''
    for chunk_file in chunk_files:
        print(f"  Reading: {chunk_file}")
        with open(chunk_file, 'rb') as f:
            base64_data += f.read()
    
    print(f"Total base64 size: {len(base64_data):,} bytes ({len(base64_data) / (1024*1024):.2f} MB)")
    
    # Decode base64
    print("Decoding from base64...")
    try:
        file_data = base64.b64decode(base64_data)
    except Exception as e:
        print(f"Error decoding base64: {e}")
        return False
    
    print(f"Decoded size: {len(file_data):,} bytes ({len(file_data) / (1024*1024):.2f} MB)")
    
    # Write output file
    print(f"Writing to: {output_file}")
    with open(output_file, 'wb') as f:
        f.write(file_data)
    
    print(f"\n✓ Successfully reconstructed {output_file}")
    return True


def main():
    if len(sys.argv) < 2:
        print("Usage:")
        print("  Encode: python convert_base64.py encode <zip_file>")
        print("  Decode: python convert_base64.py decode <prefix_or_manifest> [output_file]")
        print("\nExamples:")
        print("  python convert_base64.py encode all-MiniLM-L6-v2.zip")
        print("  python convert_base64.py decode all-MiniLM-L6-v2")
        print("  python convert_base64.py decode all-MiniLM-L6-v2.b64.manifest")
        sys.exit(1)
    
    command = sys.argv[1].lower()
    
    if command == 'encode':
        if len(sys.argv) < 3:
            print("Error: Please specify a zip file to encode")
            sys.exit(1)
        zip_file = sys.argv[2]
        success = zip_to_base64_chunks(zip_file)
        sys.exit(0 if success else 1)
    
    elif command == 'decode':
        if len(sys.argv) < 3:
            print("Error: Please specify a prefix or manifest file to decode")
            sys.exit(1)
        prefix_or_manifest = sys.argv[2]
        output_file = sys.argv[3] if len(sys.argv) > 3 else None
        success = base64_chunks_to_zip(prefix_or_manifest, output_file)
        sys.exit(0 if success else 1)
    
    else:
        print(f"Error: Unknown command '{command}'")
        print("Use 'encode' or 'decode'")
        sys.exit(1)


if __name__ == '__main__':
    main()

